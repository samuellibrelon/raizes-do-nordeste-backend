"""Cria unidades e identidades.

Revision: 0001_foundation
"""

import sqlalchemy as sa
from alembic import op

revision = "0001_foundation"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "units",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("region", sa.String(60), nullable=False),
        sa.Column("active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.CheckConstraint("name <> '' AND region <> ''", name="ck_units_name_region"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "principals",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("unit_id", sa.Uuid(), nullable=True),
        sa.Column("kind", sa.String(11), nullable=False),
        sa.Column("role", sa.String(12), nullable=True),
        sa.Column("login", sa.String(254), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.CheckConstraint(
            "kind IN ('HUMANO', 'DISPOSITIVO')", name="ck_principals_kind"
        ),
        sa.CheckConstraint(
            "role IN ('ADMIN_MATRIZ', 'GERENTE', 'ATENDENTE', 'COZINHA', 'CLIENTE')",
            name="ck_principals_role",
        ),
        sa.CheckConstraint(
            "login <> '' AND login = lower(login)", name="ck_principals_login"
        ),
        sa.CheckConstraint(
            "(kind = 'DISPOSITIVO' AND role IS NULL AND unit_id IS NOT NULL) OR "
            "(kind = 'HUMANO' AND role IS NOT NULL AND "
            "((role IN ('CLIENTE', 'ADMIN_MATRIZ') AND unit_id IS NULL) OR "
            "(role IN ('GERENTE', 'ATENDENTE', 'COZINHA') AND unit_id IS NOT NULL)))",
            name="ck_principals_scope",
        ),
        sa.ForeignKeyConstraint(
            ["unit_id"], ["units.id"], name="fk_principals_unit_id"
        ),
        sa.UniqueConstraint("login", name="uq_principals_login"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_principals_unit_id", "principals", ["unit_id"])


def downgrade() -> None:
    op.drop_index("ix_principals_unit_id", table_name="principals")
    op.drop_table("principals")
    op.drop_table("units")
