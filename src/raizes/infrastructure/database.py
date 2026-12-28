"""Fábrica SQLAlchemy para PostgreSQL."""

from pydantic import SecretStr
from sqlalchemy import Engine, create_engine


def build_engine(database_url: SecretStr) -> Engine:
    return create_engine(
        database_url.get_secret_value(),
        hide_parameters=True,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 3},
    )
