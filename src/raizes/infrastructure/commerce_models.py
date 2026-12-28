"""Tabelas do núcleo transacional e do simulador."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Numeric,
    String,
    UniqueConstraint,
    Uuid,
    func,
    text,
    true,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from raizes.domain.commerce import AttemptStatus, Channel, OrderStatus
from raizes.infrastructure.models import Base


def enum_constraint(column, values, name):
    return CheckConstraint(
        f"{column} IN ({', '.join(repr(str(v)) for v in values)})", name=name
    )


class ProductRow(Base):
    __tablename__ = "products"
    __table_args__ = (UniqueConstraint("sku", name="uq_products_sku"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    sku: Mapped[str] = mapped_column(String(40))
    name: Mapped[str] = mapped_column(String(120))
    active: Mapped[bool] = mapped_column(Boolean, server_default=true())


class OfferRow(Base):
    __tablename__ = "offers"
    __table_args__ = (CheckConstraint("unit_price > 0", name="ck_offers_price"),)

    unit_id: Mapped[UUID] = mapped_column(ForeignKey("units.id"), primary_key=True)
    product_id: Mapped[UUID] = mapped_column(
        ForeignKey("products.id"), primary_key=True
    )
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    active: Mapped[bool] = mapped_column(Boolean, server_default=true())


class StockRow(Base):
    __tablename__ = "stock_balances"
    __table_args__ = (
        ForeignKeyConstraint(
            ["unit_id", "product_id"], ["offers.unit_id", "offers.product_id"]
        ),
        CheckConstraint(
            "reserved >= 0 AND reserved <= on_hand", name="ck_stock_available"
        ),
    )

    unit_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    product_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    on_hand: Mapped[int] = mapped_column(BigInteger, default=0)
    reserved: Mapped[int] = mapped_column(BigInteger, default=0)


class OrderRow(Base):
    __tablename__ = "orders"
    __table_args__ = (
        UniqueConstraint("id", "unit_id", name="uq_orders_unit_identity"),
        UniqueConstraint("id", "customer_id", name="uq_orders_customer_identity"),
        enum_constraint("channel", Channel, "ck_orders_channel"),
        enum_constraint("status", OrderStatus, "ck_orders_status"),
        CheckConstraint(
            "(channel IN ('APP', 'WEB', 'PICKUP') AND customer_id IS NOT NULL) OR "
            "(channel IN ('BALCAO', 'TOTEM') AND customer_id IS NULL)",
            name="ck_orders_channel_customer",
        ),
        CheckConstraint(
            "total > 0 AND expires_at > created_at", name="ck_orders_validity"
        ),
        Index(
            "ix_orders_unit_channel_created", "unit_id", "channel", "created_at", "id"
        ),
        Index("ix_orders_customer_created", "customer_id", "created_at", "id"),
        Index("ix_orders_channel_created", "channel", "created_at", "id"),
        Index("ix_orders_created_at", "created_at"),
        Index("ix_orders_unit_created_at", "unit_id", "created_at"),
        Index(
            "ix_orders_waiting_expiry",
            "expires_at",
            postgresql_where=text("status = 'AGUARDANDO_PAGAMENTO'"),
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    unit_id: Mapped[UUID] = mapped_column(ForeignKey("units.id"))
    customer_id: Mapped[UUID | None] = mapped_column(ForeignKey("principals.id"))
    created_by: Mapped[UUID] = mapped_column(ForeignKey("principals.id"))
    channel: Mapped[str] = mapped_column(String(8))
    status: Mapped[str] = mapped_column(String(24))
    total: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class ItemRow(Base):
    __tablename__ = "order_items"
    __table_args__ = (
        ForeignKeyConstraint(["order_id", "unit_id"], ["orders.id", "orders.unit_id"]),
        ForeignKeyConstraint(
            ["unit_id", "product_id"], ["offers.unit_id", "offers.product_id"]
        ),
        CheckConstraint("quantity > 0 AND unit_price > 0", name="ck_items_values"),
    )

    order_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    product_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    unit_id: Mapped[UUID] = mapped_column(Uuid)
    quantity: Mapped[int]
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2))


class ReservationRow(Base):
    __tablename__ = "stock_reservations"
    __table_args__ = (
        ForeignKeyConstraint(
            ["order_id", "product_id"],
            ["order_items.order_id", "order_items.product_id"],
        ),
        CheckConstraint(
            "(status = 'ACTIVE' AND closed_at IS NULL) OR "
            "(status IN ('CONSUMED', 'RELEASED') AND closed_at IS NOT NULL)",
            name="ck_reservation_lifecycle",
        ),
    )

    order_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    product_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    status: Mapped[str] = mapped_column(String(8))
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class MovementRow(Base):
    __tablename__ = "stock_movements"
    __table_args__ = (
        ForeignKeyConstraint(
            ["unit_id", "product_id"],
            ["stock_balances.unit_id", "stock_balances.product_id"],
        ),
        ForeignKeyConstraint(["order_id", "unit_id"], ["orders.id", "orders.unit_id"]),
        ForeignKeyConstraint(
            ["order_id", "product_id"],
            ["order_items.order_id", "order_items.product_id"],
        ),
        CheckConstraint(
            "quantity > 0 AND ((kind IN ('RESERVE','RELEASE','SALE') AND order_id IS NOT NULL) OR "
            "(kind IN ('ADJUST_IN','ADJUST_OUT') AND order_id IS NULL AND actor_id IS NOT NULL))",
            name="ck_movements_kind",
        ),
        Index(
            "uq_movements_order_item_kind",
            "order_id",
            "product_id",
            "kind",
            unique=True,
            postgresql_where=text("order_id IS NOT NULL"),
        ),
        Index("ix_movements_unit_created", "unit_id", "created_at", "id"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    unit_id: Mapped[UUID] = mapped_column(Uuid)
    product_id: Mapped[UUID] = mapped_column(Uuid)
    order_id: Mapped[UUID | None] = mapped_column(Uuid)
    actor_id: Mapped[UUID | None] = mapped_column(ForeignKey("principals.id"))
    kind: Mapped[str] = mapped_column(String(12))
    quantity: Mapped[int] = mapped_column(BigInteger)
    reason: Mapped[str | None] = mapped_column(String(40))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class HistoryRow(Base):
    __tablename__ = "order_status_history"
    __table_args__ = (
        enum_constraint("from_status", OrderStatus, "ck_history_previous"),
        enum_constraint("to_status", OrderStatus, "ck_history_status"),
        CheckConstraint(
            "from_status IS DISTINCT FROM to_status", name="ck_history_changed"
        ),
        Index("ix_history_order_date", "order_id", "occurred_at", "id"),
        Index(
            "uq_history_delivered_order",
            "order_id",
            unique=True,
            postgresql_where=text("to_status = 'ENTREGUE'"),
        ),
        Index(
            "ix_history_delivery_period",
            "occurred_at",
            "order_id",
            postgresql_where=text("to_status = 'ENTREGUE'"),
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    order_id: Mapped[UUID] = mapped_column(ForeignKey("orders.id"))
    actor_id: Mapped[UUID | None] = mapped_column(ForeignKey("principals.id"))
    from_status: Mapped[str | None] = mapped_column(String(24))
    to_status: Mapped[str] = mapped_column(String(24))
    reason: Mapped[str] = mapped_column(String(40))
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class AuditRow(Base):
    __tablename__ = "audit_events"
    __table_args__ = (Index("ix_audit_unit_date", "unit_id", "occurred_at", "id"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    actor_id: Mapped[UUID | None] = mapped_column(ForeignKey("principals.id"))
    unit_id: Mapped[UUID | None] = mapped_column(ForeignKey("units.id"))
    resource_type: Mapped[str] = mapped_column(String(32))
    resource_id: Mapped[UUID | None] = mapped_column(Uuid)
    action: Mapped[str] = mapped_column(String(40))
    result: Mapped[str] = mapped_column(String(40))
    request_id: Mapped[UUID] = mapped_column(Uuid)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class PaymentRow(Base):
    __tablename__ = "payment_attempts"
    __table_args__ = (
        UniqueConstraint("order_id", "number", name="uq_payment_order_attempt"),
        UniqueConstraint("reference", name="uq_payment_reference"),
        Index("ix_payment_started_at", "started_at"),
        enum_constraint("status", AttemptStatus, "ck_payment_status"),
        CheckConstraint(
            "number BETWEEN 1 AND 2 AND amount > 0 AND dispatches >= 0",
            name="ck_payment_attempt_values",
        ),
        CheckConstraint(
            "(status IN ('PENDING','TECHNICAL_FAILURE')) = (decided_at IS NULL)",
            name="ck_payment_decision_time",
        ),
        Index(
            "uq_payment_open",
            "order_id",
            unique=True,
            postgresql_where=text("status IN ('PENDING','TECHNICAL_FAILURE')"),
        ),
        Index(
            "uq_payment_approved",
            "order_id",
            unique=True,
            postgresql_where=text("status = 'APPROVED'"),
        ),
        Index(
            "ix_payment_reconcile",
            "reconcile_by",
            postgresql_where=text("status IN ('PENDING','TECHNICAL_FAILURE')"),
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    order_id: Mapped[UUID] = mapped_column(ForeignKey("orders.id"))
    number: Mapped[int]
    reference: Mapped[UUID] = mapped_column(Uuid)
    status: Mapped[str] = mapped_column(String(20))
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reconcile_by: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    dispatches: Mapped[int] = mapped_column(default=0)


class PaymentEventRow(Base):
    __tablename__ = "payment_events"
    __table_args__ = (
        Index("ix_payment_events_attempt", "attempt_id", "occurred_at"),
        Index(
            "ix_payment_technical_period",
            "occurred_at",
            postgresql_where=text("kind IN ('TIMEOUT','INDISPONIVEL')"),
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    attempt_id: Mapped[UUID] = mapped_column(ForeignKey("payment_attempts.id"))
    kind: Mapped[str] = mapped_column(String(30))
    request_id: Mapped[UUID] = mapped_column(Uuid)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class GatewayOutcomeRow(Base):
    __tablename__ = "mock_gateway_outcomes"
    __table_args__ = (
        enum_constraint(
            "outcome",
            (
                AttemptStatus.APPROVED,
                AttemptStatus.DECLINED,
                AttemptStatus.NOT_PROCESSED,
            ),
            "ck_gateway_outcome",
        ),
    )

    reference: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    outcome: Mapped[str] = mapped_column(String(16))
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class IdempotencyRow(Base):
    __tablename__ = "idempotency_records"
    __table_args__ = (
        UniqueConstraint("attempt_id", name="uq_idempotency_attempt"),
        CheckConstraint(
            "(response_status IS NULL) = (response_body IS NULL)",
            name="ck_idempotency_response",
        ),
    )

    actor_id: Mapped[UUID] = mapped_column(
        ForeignKey("principals.id"), primary_key=True
    )
    operation: Mapped[str] = mapped_column(String(24), primary_key=True)
    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    order_id: Mapped[UUID | None] = mapped_column(ForeignKey("orders.id"))
    attempt_id: Mapped[UUID | None] = mapped_column(ForeignKey("payment_attempts.id"))
    movement_id: Mapped[UUID | None] = mapped_column(ForeignKey("stock_movements.id"))
    payload_fingerprint: Mapped[str] = mapped_column(String(64))
    response_status: Mapped[int | None]
    response_body: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
