"""Agregações PostgreSQL com grãos separados e snapshot consistente."""

from contextlib import contextmanager

from sqlalchemy import and_, case, extract, func, literal, or_, select

from raizes.application.indicators import MIN_PROCESSING_SAMPLE, decimal_string, percent
from raizes.domain.commerce import AttemptStatus, Channel, OrderStatus
from raizes.infrastructure.commerce_models import (
    HistoryRow,
    ItemRow,
    OfferRow,
    OrderRow,
    PaymentEventRow,
    PaymentRow,
    ProductRow,
    StockRow,
)
from raizes.infrastructure.models import UnitRow


def _within(column, period):
    return and_(column >= period.start, column < period.end)


def _scoped_orders(period):
    query = select(
        OrderRow.id,
        OrderRow.unit_id,
        OrderRow.channel,
        OrderRow.status,
        OrderRow.total,
        OrderRow.created_at,
    )
    if period.unit_id is not None:
        query = query.where(OrderRow.unit_id == period.unit_id)
    if period.channel is not None:
        query = query.where(OrderRow.channel == period.channel)
    return query.cte("scoped_orders")


def _completed(scoped, period):
    return (
        select(
            scoped.c.id,
            scoped.c.channel,
            scoped.c.total,
            scoped.c.created_at,
            HistoryRow.occurred_at.label("delivered_at"),
        )
        .join(HistoryRow, HistoryRow.order_id == scoped.c.id)
        .where(
            HistoryRow.to_status == OrderStatus.DELIVERED,
            _within(HistoryRow.occurred_at, period),
        )
        .cte("completed")
    )


class OperationalReports:
    def __init__(self, engine):
        self.engine = engine

    @contextmanager
    def snapshot(self):
        with (
            self.engine.connect().execution_options(
                isolation_level="REPEATABLE READ"
            ) as connection,
            connection.begin(),
        ):
            connection.exec_driver_sql("SET TRANSACTION READ ONLY")
            yield connection

    def operations(self, period):
        scoped = _scoped_orders(period)
        created = (
            select(scoped).where(_within(scoped.c.created_at, period)).cte("created")
        )
        delivered = _completed(scoped, period)
        duration = extract("epoch", delivered.c.delivered_at - delivered.c.created_at)
        valid_duration = delivered.c.delivered_at >= delivered.c.created_at

        with self.snapshot() as connection:
            current = connection.execute(
                select(created.c.status, func.count()).group_by(created.c.status)
            ).all()
            by_status = dict(current)
            count = sum(by_status.values())
            completed = connection.execute(
                select(
                    func.count(),
                    func.coalesce(func.sum(delivered.c.total), 0),
                    func.avg(delivered.c.total),
                    func.count().filter(valid_duration),
                    func.avg(duration).filter(valid_duration),
                )
            ).one()
            n_sales, revenue, average, sample, seconds = completed
            created_channels = dict(
                connection.execute(
                    select(created.c.channel, func.count()).group_by(created.c.channel)
                ).all()
            )
            delivered_channels = {
                channel: (n, amount)
                for channel, n, amount in connection.execute(
                    select(
                        delivered.c.channel, func.count(), func.sum(delivered.c.total)
                    ).group_by(delivered.c.channel)
                )
            }
            product_qty = func.sum(ItemRow.quantity).label("quantity")
            products = connection.execute(
                select(
                    ProductRow.id,
                    ProductRow.name,
                    product_qty,
                    func.sum(ItemRow.quantity * ItemRow.unit_price),
                )
                .join(ItemRow, ItemRow.product_id == ProductRow.id)
                .join(delivered, delivered.c.id == ItemRow.order_id)
                .group_by(ProductRow.id, ProductRow.name)
                .order_by(product_qty.desc(), ProductRow.id)
                .limit(10)
            ).all()
            attempt_groups = dict(
                connection.execute(
                    select(PaymentRow.status, func.count())
                    .join(scoped, scoped.c.id == PaymentRow.order_id)
                    .where(_within(PaymentRow.started_at, period))
                    .group_by(PaymentRow.status)
                ).all()
            )
            incidents = dict(
                connection.execute(
                    select(PaymentEventRow.kind, func.count())
                    .join(PaymentRow, PaymentRow.id == PaymentEventRow.attempt_id)
                    .join(scoped, scoped.c.id == PaymentRow.order_id)
                    .where(
                        PaymentEventRow.kind.in_(("TIMEOUT", "INDISPONIVEL")),
                        _within(PaymentEventRow.occurred_at, period),
                    )
                    .group_by(PaymentEventRow.kind)
                ).all()
            )

        cancelled = by_status.get(OrderStatus.CANCELED, 0)
        approved = attempt_groups.get(AttemptStatus.APPROVED, 0)
        declined = attempt_groups.get(AttemptStatus.DECLINED, 0)
        channels = []
        for channel in Channel:
            orders = created_channels.get(channel, 0)
            sales, amount = delivered_channels.get(channel, (0, 0))
            channels.append(
                {
                    "canalPedido": channel,
                    "pedidos": orders,
                    "participacaoPct": percent(orders, count),
                    "vendasConcluidas": sales,
                    "valorVendasConcluidas": decimal_string(amount),
                }
            )
        return {
            "escopo": "UNIDADE" if period.unit_id else "REDE",
            "unidadeId": period.unit_id,
            "inicio": period.start,
            "fim": period.end,
            "canalPedido": period.channel,
            "pedidos": count,
            "vendasConcluidas": n_sales,
            "valorVendasConcluidas": decimal_string(revenue),
            "ticketMedio": decimal_string(average) if average is not None else None,
            "porStatus": {status: by_status.get(status, 0) for status in OrderStatus},
            "porCanal": channels,
            "cancelados": cancelled,
            "taxaCancelamentoPct": percent(cancelled, count),
            "tempoMedioProcessamentoSegundos": decimal_string(seconds)
            if sample >= MIN_PROCESSING_SAMPLE
            else None,
            "amostraTempoProcessamento": sample,
            "amostraMinimaTempoProcessamento": MIN_PROCESSING_SAMPLE,
            "produtosMaisVendidos": [
                {
                    "produtoId": pid,
                    "nome": name,
                    "quantidade": qty,
                    "valorVendasConcluidas": decimal_string(amount),
                }
                for pid, name, qty, amount in products
            ],
            "pagamentos": {
                "tentativas": sum(attempt_groups.values()),
                "aprovadas": approved,
                "recusadas": declined,
                "porEstadoTentativa": {
                    status: attempt_groups.get(status, 0) for status in AttemptStatus
                },
                "taxaRecusaPct": percent(declined, approved + declined),
                "eventosTimeout": incidents.get("TIMEOUT", 0),
                "eventosIndisponibilidade": incidents.get("INDISPONIVEL", 0),
            },
        }

    def inventory(self, unit_id, product_id, threshold, state, page, limit):
        available = StockRow.on_hand - StockRow.reserved
        unavailable = or_(
            ~OfferRow.active, ~ProductRow.active, ~UnitRow.active, available == 0
        )
        classification = case(
            (unavailable, literal("INDISPONIVEL")),
            (available <= threshold, literal("CRITICO")),
            else_=literal("DISPONIVEL"),
        )
        query = (
            select(
                StockRow.unit_id,
                StockRow.product_id,
                ProductRow.name,
                StockRow.on_hand,
                StockRow.reserved,
                available.label("available"),
                classification.label("state"),
            )
            .join(
                OfferRow,
                and_(
                    OfferRow.unit_id == StockRow.unit_id,
                    OfferRow.product_id == StockRow.product_id,
                ),
            )
            .join(ProductRow, ProductRow.id == StockRow.product_id)
            .join(UnitRow, UnitRow.id == StockRow.unit_id)
        )
        if unit_id is not None:
            query = query.where(StockRow.unit_id == unit_id)
        if product_id is not None:
            query = query.where(StockRow.product_id == product_id)
        stock = query.cte("inventory")
        filtered = (
            select(stock)
            if state is None
            else select(stock).where(stock.c.state == state)
        )

        with self.snapshot() as connection:
            timestamp = connection.scalar(select(func.transaction_timestamp()))
            summary = connection.execute(
                select(
                    func.count(),
                    func.count().filter(stock.c.state == "INDISPONIVEL"),
                    func.count().filter(stock.c.state == "CRITICO"),
                    func.coalesce(func.sum(stock.c.on_hand), 0),
                    func.coalesce(func.sum(stock.c.reserved), 0),
                    func.coalesce(func.sum(stock.c.available), 0),
                )
            ).one()
            total = (
                connection.scalar(select(func.count()).select_from(filtered.subquery()))
                if state
                else summary[0]
            )
            rows = connection.execute(
                filtered.order_by(
                    stock.c.available, stock.c.unit_id, stock.c.product_id
                )
                .offset((page - 1) * limit)
                .limit(limit)
            ).all()
        return {
            "escopo": "UNIDADE" if unit_id else "REDE",
            "unidadeId": unit_id,
            "produtoId": product_id,
            "observadoEm": timestamp,
            "limiar": threshold,
            "situacao": state,
            "ofertas": summary[0],
            "ofertasIndisponiveis": summary[1],
            "ofertasCriticas": summary[2],
            "saldoFisico": summary[3],
            "reservado": summary[4],
            "disponivel": summary[5],
            "total": total,
            "page": page,
            "limit": limit,
            "items": [
                {
                    "unidadeId": row.unit_id,
                    "produtoId": row.product_id,
                    "nome": row.name,
                    "saldoFisico": row.on_hand,
                    "reservado": row.reserved,
                    "disponivel": row.available,
                    "situacao": row.state,
                }
                for row in rows
            ],
        }
