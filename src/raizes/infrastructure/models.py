"""Mapeamento relacional da fundação, alinhado às migrations."""

from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Enum,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    Uuid,
    true,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from raizes.domain.identity import PrincipalKind, Role


class Base(DeclarativeBase):
    pass


class UnitRow(Base):
    __tablename__ = "units"
    __table_args__ = (
        CheckConstraint("name <> '' AND region <> ''", name="ck_units_name_region"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    region: Mapped[str] = mapped_column(String(60))
    active: Mapped[bool] = mapped_column(Boolean, server_default=true())


class PrincipalRow(Base):
    __tablename__ = "principals"
    __table_args__ = (
        UniqueConstraint("login", name="uq_principals_login"),
        CheckConstraint(
            "login <> '' AND login = lower(login)", name="ck_principals_login"
        ),
        CheckConstraint(
            "(kind = 'DISPOSITIVO' AND role IS NULL AND unit_id IS NOT NULL) OR "
            "(kind = 'HUMANO' AND role IS NOT NULL AND "
            "((role IN ('CLIENTE', 'ADMIN_MATRIZ') AND unit_id IS NULL) OR "
            "(role IN ('GERENTE', 'ATENDENTE', 'COZINHA') AND unit_id IS NOT NULL)))",
            name="ck_principals_scope",
        ),
        Index("ix_principals_unit_id", "unit_id"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    unit_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("units.id", name="fk_principals_unit_id")
    )
    kind: Mapped[PrincipalKind] = mapped_column(
        Enum(
            PrincipalKind,
            values_callable=lambda members: [item.value for item in members],
            native_enum=False,
            create_constraint=True,
            name="ck_principals_kind",
        ),
    )
    role: Mapped[Role | None] = mapped_column(
        Enum(
            Role,
            values_callable=lambda members: [item.value for item in members],
            native_enum=False,
            create_constraint=True,
            name="ck_principals_role",
        ),
    )
    login: Mapped[str] = mapped_column(String(254))
    password_hash: Mapped[str] = mapped_column(String(255))
    active: Mapped[bool] = mapped_column(Boolean, server_default=true())
