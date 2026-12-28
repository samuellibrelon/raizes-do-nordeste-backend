"""Executa migrations usando a mesma conexão PostgreSQL da aplicação."""

from alembic import context

from raizes.config import Settings
from raizes.infrastructure import (
    commerce_models,  # noqa: F401 - registra as tabelas no metadata.
    loyalty_models,  # noqa: F401 - registra as tabelas no metadata.
)
from raizes.infrastructure.database import build_engine
from raizes.infrastructure.models import Base

config = context.config


def upgrade_with_connection(connection) -> None:
    context.configure(
        connection=connection, target_metadata=Base.metadata, compare_type=True
    )
    with context.begin_transaction():
        context.run_migrations()


def run() -> None:
    supplied_connection = config.attributes.get("connection")
    if supplied_connection is not None:
        upgrade_with_connection(supplied_connection)
        return

    settings = Settings()
    if context.is_offline_mode():
        context.configure(
            dialect_name="postgresql", target_metadata=Base.metadata, literal_binds=True
        )
        with context.begin_transaction():
            context.run_migrations()
        return

    engine = build_engine(settings.database_url)
    try:
        with engine.connect() as connection:
            upgrade_with_connection(connection)
    finally:
        engine.dispose()


run()
