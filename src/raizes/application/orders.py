"""Criação, consulta, transições e reservas de pedidos."""

from collections import defaultdict
from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

from raizes.application.catalog import active_unit
from raizes.application.errors import BusinessError, PermissionDenied, conflict
from raizes.application.loyalty import credit_for_delivery
from raizes.application.operations import remember, require_resource
from raizes.domain.commerce import (
    OPERATIONAL_TRANSITIONS,
    OrderStatus,
    available,
    permitted_channels,
)
from raizes.domain.identity import PrincipalKind, Role
from raizes.infrastructure.commerce_models import (
    HistoryRow,
    ItemRow,
    MovementRow,
    OrderRow,
    ReservationRow,
)


def order_view(order, items, actor):
    kitchen = actor.role == Role.KITCHEN
    body = {
        "id": str(order.id),
        "unidadeId": str(order.unit_id),
        "canalPedido": order.channel,
        "status": order.status,
        "itens": [
            {"produtoId": str(item.product_id), "quantidade": item.quantity}
            | ({} if kitchen else {"precoUnitario": f"{item.unit_price:.2f}"})
            for item in items
        ],
    }
    if not kitchen:
        body.update(
            total=f"{order.total:.2f}",
            createdAt=order.created_at.isoformat(),
            expiraEm=order.expires_at.isoformat(),
        )
    if actor.role == Role.CUSTOMER:
        body["clienteId"] = str(order.customer_id)
    return body


def orders_page(store, actor, page, limit, **filters):
    if actor.kind == PrincipalKind.DEVICE:
        raise PermissionDenied
    rows, total = store.orders(actor, page, limit, **filters)
    items_by_order = defaultdict(list)
    if rows:
        for item in store.items([row.id for row in rows]):
            items_by_order[item.order_id].append(item)
    return [order_view(row, items_by_order[row.id], actor) for row in rows], total


def record_transition(op, order, status, reason):
    previous = order.status
    order.status = status
    op.store.add(
        HistoryRow(
            order_id=order.id,
            actor_id=op.actor.id if op.actor else None,
            from_status=previous,
            to_status=status,
            reason=reason,
        )
    )
    if previous is not None:
        op.audit("MUDAR_STATUS", "PEDIDO", order.id, order.unit_id, result=status)


def _move(op, order, item, kind, reason=None):
    op.store.add(
        MovementRow(
            unit_id=order.unit_id,
            product_id=item.product_id,
            order_id=order.id,
            actor_id=op.actor.id if op.actor else None,
            kind=kind,
            quantity=item.quantity,
            reason=reason,
        )
    )


def create_order(op, unit_id, channel, items, key, clock, reservation_minutes):
    channels = permitted_channels(op.actor)
    if not channels:
        raise PermissionDenied
    if channel not in channels:
        raise BusinessError(
            403,
            "CANAL_NAO_PERMITIDO",
            "Canal incompatível com a identidade autenticada.",
        )
    if op.actor.role != Role.CUSTOMER:
        op.require_unit_scope(unit_id)
    items = sorted(items)
    record = op.idempotency(
        "order_create",
        key,
        [str(unit_id), channel, [(str(pid), qty) for pid, qty in items]],
    )
    if record.response_body is not None:
        return record.response_body
    active_unit(op.store, unit_id, share=True)

    order_id = uuid4()
    rows = []
    for product_id, quantity in items:
        product = require_resource(op.store.product(product_id, share=True))
        offer = op.store.offer(unit_id, product_id, share=True)
        if not product.active or offer is None or not offer.active:
            raise conflict(
                "OFERTA_INDISPONIVEL", "Produto sem oferta ativa nesta unidade."
            )
        rows.append(
            ItemRow(
                order_id=order_id,
                unit_id=unit_id,
                product_id=product_id,
                quantity=quantity,
                unit_price=offer.unit_price,
            )
        )

    for item in rows:
        stock = require_resource(op.store.stock(unit_id, item.product_id, lock=True))
        if available(stock.on_hand, stock.reserved) < item.quantity:
            raise conflict(
                "ESTOQUE_INSUFICIENTE", "Não há estoque disponível para todos os itens."
            )
        stock.reserved += item.quantity

    total = sum((item.quantity * item.unit_price for item in rows), Decimal("0.00"))
    if total > Decimal("9999999999.99"):
        raise BusinessError(
            422, "VALOR_FORA_DO_LIMITE", "Total acima do limite do pedido."
        )
    now = clock()
    order = OrderRow(
        id=order_id,
        unit_id=unit_id,
        created_by=op.actor.id,
        channel=channel,
        customer_id=op.actor.id if op.actor.role == Role.CUSTOMER else None,
        status=OrderStatus.WAITING,
        total=total,
        created_at=now,
        expires_at=now + timedelta(minutes=reservation_minutes),
    )
    op.store.add(order)
    op.store.flush()
    op.store.add(
        HistoryRow(
            order_id=order.id,
            actor_id=op.actor.id,
            to_status=OrderStatus.WAITING,
            reason="CRIACAO",
        )
    )
    op.store.add(*rows)
    op.store.flush()
    for item in rows:
        op.store.add(
            ReservationRow(
                order_id=order.id, product_id=item.product_id, status="ACTIVE"
            )
        )
        _move(op, order, item, "RESERVE")
    op.audit("CRIAR_PEDIDO", "PEDIDO", order.id, unit_id)
    op.audit("RESERVAR_ESTOQUE", "PEDIDO", order.id, unit_id)
    record.order_id = order.id
    body = remember(record, order_view(order, rows, op.actor))
    op.store.commit()
    return body


def close_reservations(op, order, *, sale, now, reason):
    items = {item.product_id: item for item in op.store.items([order.id])}
    reservations = op.store.reservations(order.id)
    if len(reservations) != len(items) or any(
        row.status != "ACTIVE" for row in reservations
    ):
        raise RuntimeError("Reserva ativa inconsistente com os itens do pedido")
    for reservation in reservations:
        item = items[reservation.product_id]
        stock = require_resource(
            op.store.stock(order.unit_id, item.product_id, lock=True)
        )
        stock.reserved -= item.quantity
        if sale:
            stock.on_hand -= item.quantity
        reservation.status = "CONSUMED" if sale else "RELEASED"
        reservation.closed_at = now
        _move(op, order, item, "SALE" if sale else "RELEASE", reason)
    op.audit(
        "BAIXAR_ESTOQUE" if sale else "LIBERAR_ESTOQUE",
        "PEDIDO",
        order.id,
        order.unit_id,
        result=reason,
    )


def cancel_waiting(op, order, reason, now):
    close_reservations(op, order, sale=False, now=now, reason=reason)
    record_transition(op, order, OrderStatus.CANCELED, reason)
    op.audit("CANCELAR_PEDIDO", "PEDIDO", order.id, order.unit_id, result=reason)


def cancel_order(op, order_id, reason, now):
    role = op.actor.role
    if role not in {Role.CUSTOMER, Role.ADMIN, Role.MANAGER}:
        raise PermissionDenied
    if role == Role.CUSTOMER and reason != "DESISTENCIA":
        raise PermissionDenied
    order = require_resource(op.store.order(order_id, op.actor, lock=True))
    if order.status != OrderStatus.WAITING:
        raise conflict(
            "TRANSICAO_INVALIDA", "Somente pedidos pendentes podem ser cancelados."
        )
    if op.store.open_attempt(order.id) is not None:
        raise conflict(
            "OPERACAO_EM_ANDAMENTO", "O pagamento tem resultado ainda em aberto."
        )
    cancel_waiting(op, order, reason, now)
    body = {"pedidoId": str(order.id), "status": order.status, "motivo": reason}
    op.store.commit()
    return body


def change_status(op, order_id, status, loyalty_policy):
    previous, role = OPERATIONAL_TRANSITIONS[status]
    if op.actor.role != role:
        raise PermissionDenied
    order = require_resource(op.store.order(order_id, op.actor, lock=True))
    if order.status != previous:
        raise conflict(
            "TRANSICAO_INVALIDA", "O pedido não está na etapa anterior necessária."
        )
    record_transition(op, order, status, "OPERACAO_UNIDADE")
    if status == OrderStatus.DELIVERED:
        credit_for_delivery(op, order, loyalty_policy)
    body = order_view(order, op.store.items([order.id]), op.actor)
    op.store.commit()
    return body
