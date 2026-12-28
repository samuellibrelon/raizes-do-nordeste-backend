"""Consultas SQL, locks e gravações do núcleo de negócio."""

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from raizes.application.errors import conflict
from raizes.domain.commerce import KITCHEN_QUEUE, OPEN_ATTEMPTS, OrderStatus
from raizes.domain.identity import PrincipalKind, Role
from raizes.infrastructure.commerce_models import (
    AuditRow,
    HistoryRow,
    IdempotencyRow,
    ItemRow,
    MovementRow,
    OfferRow,
    OrderRow,
    PaymentRow,
    ProductRow,
    ReservationRow,
    StockRow,
)
from raizes.infrastructure.models import UnitRow


class CommerceStore:
    def __init__(self, session):
        self.session = session

    def add(self, *rows):
        self.session.add_all(rows)

    def flush(self):
        self.session.flush()

    def commit(self):
        self.session.commit()

    def _one(self, statement, *, lock=False, share=False):
        if lock or share:
            statement = statement.with_for_update(read=share).execution_options(
                populate_existing=True
            )
        return self.session.scalar(statement)

    def _page(self, statement, page, limit, *, columns=False):
        total = self.session.scalar(
            select(func.count()).select_from(statement.order_by(None).subquery())
        )
        result = self.session.execute(statement.offset((page - 1) * limit).limit(limit))
        return (result.all() if columns else result.scalars().all()), total

    def units(self, page, limit, region=None):
        statement = (
            select(UnitRow).where(UnitRow.active).order_by(UnitRow.name, UnitRow.id)
        )
        if region is not None:
            statement = statement.where(UnitRow.region == region)
        return self._page(statement, page, limit)

    def products(self, page, limit, active=None):
        statement = select(ProductRow).order_by(ProductRow.sku)
        if active is not None:
            statement = statement.where(ProductRow.active == active)
        return self._page(statement, page, limit)

    def unit(self, unit_id, **lock):
        return self._one(select(UnitRow).where(UnitRow.id == unit_id), **lock)

    def product(self, product_id, **lock):
        return self._one(select(ProductRow).where(ProductRow.id == product_id), **lock)

    def create_product(self, row):
        statement = insert(ProductRow).values(
            id=row.id, sku=row.sku, name=row.name, active=row.active
        )
        created = self.session.scalar(
            statement.on_conflict_do_nothing(index_elements=[ProductRow.sku]).returning(
                ProductRow.id
            )
        )
        if created is None:
            raise conflict("SKU_JA_CADASTRADO", "O SKU já está cadastrado.")

    def upsert_offer(self, unit_id, product_id, price, active):
        statement = insert(OfferRow).values(
            unit_id=unit_id, product_id=product_id, unit_price=price, active=active
        )
        self.session.execute(
            statement.on_conflict_do_update(
                index_elements=[OfferRow.unit_id, OfferRow.product_id],
                set_={"unit_price": price, "active": active},
            )
        )
        self.session.execute(
            insert(StockRow)
            .values(unit_id=unit_id, product_id=product_id, on_hand=0, reserved=0)
            .on_conflict_do_nothing(
                index_elements=[StockRow.unit_id, StockRow.product_id]
            )
        )

    def menu(self, unit_id, page, limit, available=None):
        statement = (
            select(OfferRow, ProductRow, StockRow)
            .join(ProductRow, ProductRow.id == OfferRow.product_id)
            .join(
                StockRow,
                (StockRow.unit_id == OfferRow.unit_id)
                & (StockRow.product_id == OfferRow.product_id),
            )
            .where(OfferRow.unit_id == unit_id, OfferRow.active, ProductRow.active)
            .order_by(ProductRow.name, ProductRow.id)
        )
        if available is not None:
            statement = statement.where(
                (StockRow.on_hand > StockRow.reserved) == available
            )
        return self._page(statement, page, limit, columns=True)

    def offer(self, unit_id, product_id, **lock):
        return self._one(
            select(OfferRow).where(
                OfferRow.unit_id == unit_id, OfferRow.product_id == product_id
            ),
            **lock,
        )

    def stock(self, unit_id, product_id, **lock):
        return self._one(
            select(StockRow).where(
                StockRow.unit_id == unit_id, StockRow.product_id == product_id
            ),
            **lock,
        )

    def stocks(self, unit_id, page, limit, product_id=None):
        query = (
            select(StockRow)
            .where(StockRow.unit_id == unit_id)
            .order_by(StockRow.product_id)
        )
        if product_id is not None:
            query = query.where(StockRow.product_id == product_id)
        return self._page(query, page, limit)

    def movements(self, unit_id, page, limit, product_id=None):
        query = (
            select(MovementRow)
            .where(MovementRow.unit_id == unit_id)
            .order_by(MovementRow.created_at.desc(), MovementRow.id.desc())
        )
        if product_id is not None:
            query = query.where(MovementRow.product_id == product_id)
        return self._page(query, page, limit)

    def idempotency(self, actor, operation, key, digest, *, create=True):
        if create:
            statement = insert(IdempotencyRow).values(
                actor_id=actor, operation=operation, key=key, payload_fingerprint=digest
            )
            self.session.execute(
                statement.on_conflict_do_nothing(
                    index_elements=[
                        IdempotencyRow.actor_id,
                        IdempotencyRow.operation,
                        IdempotencyRow.key,
                    ]
                )
            )
        record = self.session.get(
            IdempotencyRow,
            (actor, operation, key),
            with_for_update=True,
            populate_existing=True,
        )
        if record is not None and record.payload_fingerprint != digest:
            raise conflict(
                "CHAVE_JA_UTILIZADA", "Chave já associada a outra solicitação."
            )
        return record

    def payment_idempotency(self, attempt_id):
        return self._one(
            select(IdempotencyRow).where(IdempotencyRow.attempt_id == attempt_id),
            lock=True,
        )

    @staticmethod
    def _visible_orders(actor):
        query = select(OrderRow)
        if actor.kind == PrincipalKind.DEVICE:
            return query.where(
                OrderRow.unit_id == actor.unit_id,
                OrderRow.created_by == actor.id,
                OrderRow.channel == "TOTEM",
            )
        if actor.role == Role.CUSTOMER:
            return query.where(OrderRow.customer_id == actor.id)
        if actor.role == Role.ADMIN:
            return query
        query = query.where(OrderRow.unit_id == actor.unit_id)
        if actor.role == Role.KITCHEN:
            query = query.where(OrderRow.status.in_(KITCHEN_QUEUE))
        return query

    def order(self, order_id, actor=None, *, lock=False):
        query = self._visible_orders(actor) if actor is not None else select(OrderRow)
        return self._one(query.where(OrderRow.id == order_id), lock=lock)

    def orders(self, actor, page, limit, *, channel=None, status=None, unit_id=None):
        query = self._visible_orders(actor)
        if channel is not None:
            query = query.where(OrderRow.channel == channel)
        if status is not None:
            query = query.where(OrderRow.status == status)
        if unit_id is not None:
            query = query.where(OrderRow.unit_id == unit_id)
        return self._page(
            query.order_by(OrderRow.created_at.desc(), OrderRow.id.desc()), page, limit
        )

    def items(self, order_ids):
        return self.session.scalars(
            select(ItemRow)
            .where(ItemRow.order_id.in_(order_ids))
            .order_by(ItemRow.product_id)
        ).all()

    def reservations(self, order_id):
        return self.session.scalars(
            select(ReservationRow)
            .where(ReservationRow.order_id == order_id)
            .order_by(ReservationRow.product_id)
        ).all()

    def history(self, order_id, page, limit):
        query = (
            select(HistoryRow)
            .where(HistoryRow.order_id == order_id)
            .order_by(HistoryRow.occurred_at, HistoryRow.id)
        )
        return self._page(query, page, limit)

    def open_attempt(self, order_id):
        return self._one(
            select(PaymentRow).where(
                PaymentRow.order_id == order_id, PaymentRow.status.in_(OPEN_ATTEMPTS)
            )
        )

    def attempt(self, attempt_id):
        return self.session.get(PaymentRow, attempt_id, populate_existing=True)

    def attempt_count(self, order_id):
        return self.session.scalar(
            select(func.count())
            .select_from(PaymentRow)
            .where(PaymentRow.order_id == order_id)
        )

    def due_orders(self, now, limit, after=None):
        query = (
            select(OrderRow.expires_at, OrderRow.id)
            .where(OrderRow.status == OrderStatus.WAITING, OrderRow.expires_at <= now)
            .order_by(OrderRow.expires_at, OrderRow.id)
            .limit(limit)
        )
        if after is not None:
            expires_at, order_id = after
            query = query.where(
                (OrderRow.expires_at > expires_at)
                | ((OrderRow.expires_at == expires_at) & (OrderRow.id > order_id))
            )
        return self.session.execute(query).all()

    def audits(self, actor, page, limit, unit_id=None, resource_id=None, action=None):
        query = select(AuditRow)
        if actor.role != Role.ADMIN:
            query = query.where(AuditRow.unit_id == actor.unit_id)
        if unit_id is not None:
            query = query.where(AuditRow.unit_id == unit_id)
        if resource_id is not None:
            query = query.where(AuditRow.resource_id == resource_id)
        if action is not None:
            query = query.where(AuditRow.action == action)
        return self._page(
            query.order_by(AuditRow.occurred_at.desc(), AuditRow.id.desc()), page, limit
        )
