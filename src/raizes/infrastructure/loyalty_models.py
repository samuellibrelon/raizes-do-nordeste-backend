"""Históricos de consentimento e pontos, mantidos por adição de eventos."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Identity,
    Index,
    String,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from raizes.infrastructure.models import Base


class ConsentRow(Base):
    __tablename__ = "consent_events"
    __table_args__ = (
        UniqueConstraint("sequence", name="uq_consent_sequence"),
        UniqueConstraint("id", "customer_id", name="uq_consent_customer_identity"),
        CheckConstraint("purpose = 'FIDELIZACAO'", name="ck_consent_purpose"),
        CheckConstraint(
            "decision IN ('CONCEDER','REVOGAR')", name="ck_consent_decision"
        ),
        Index(
            "ix_consent_customer_purpose_sequence", "customer_id", "purpose", "sequence"
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    sequence: Mapped[int] = mapped_column(
        BigInteger, Identity(always=True), nullable=False
    )
    customer_id: Mapped[UUID] = mapped_column(ForeignKey("principals.id"))
    purpose: Mapped[str] = mapped_column(String(24))
    notice_version: Mapped[str] = mapped_column(String(32))
    decision: Mapped[str] = mapped_column(String(8))
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.clock_timestamp()
    )


class LoyaltyEntryRow(Base):
    __tablename__ = "loyalty_entries"
    __table_args__ = (
        ForeignKeyConstraint(
            ["order_id", "customer_id"],
            ["orders.id", "orders.customer_id"],
            name="fk_loyalty_order_customer",
        ),
        ForeignKeyConstraint(
            ["consent_id", "customer_id"],
            ["consent_events.id", "consent_events.customer_id"],
            name="fk_loyalty_consent_customer",
        ),
        UniqueConstraint("order_id", name="uq_loyalty_order_credit"),
        UniqueConstraint("sequence", name="uq_loyalty_sequence"),
        CheckConstraint(
            "(kind = 'CREDITO' AND points > 0 AND order_id IS NOT NULL AND benefit IS NULL) OR "
            "(kind = 'RESGATE' AND points < 0 AND order_id IS NULL "
            "AND benefit IS NOT NULL AND benefit = 'BENEFICIO_DEMONSTRATIVO')",
            name="ck_loyalty_entry_shape",
        ),
        Index("ix_loyalty_customer_sequence", "customer_id", "sequence"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    sequence: Mapped[int] = mapped_column(
        BigInteger, Identity(always=True), nullable=False
    )
    customer_id: Mapped[UUID] = mapped_column(ForeignKey("principals.id"))
    order_id: Mapped[UUID | None] = mapped_column(Uuid)
    consent_id: Mapped[UUID] = mapped_column(Uuid)
    kind: Mapped[str] = mapped_column(String(7))
    points: Mapped[int] = mapped_column(BigInteger)
    benefit: Mapped[str | None] = mapped_column(String(32))
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.clock_timestamp()
    )
