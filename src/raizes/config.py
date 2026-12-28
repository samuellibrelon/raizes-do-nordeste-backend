"""Configuração do processo, validada antes de montar a aplicação."""

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    database_url: SecretStr
    jwt_secret: SecretStr
    jwt_access_token_minutes: int = Field(default=30, ge=1, le=120)
    stock_reservation_minutes: int = Field(default=10, ge=1, le=120)
    payment_reconciliation_grace_seconds: int = Field(default=120, ge=15, le=900)
    payment_reconciliation_interval_seconds: int = Field(default=15, ge=1, le=60)
    loyalty_notice_version: str = Field(
        default="2026-01", pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,31}$"
    )
    loyalty_points_per_real: int = Field(default=1, ge=1, le=100)
    loyalty_redemption_cost: int = Field(default=10, ge=1, le=100000)
    stock_low_threshold: int = Field(default=5, ge=0, le=100000)
    demo_password: SecretStr | None = None

    @field_validator("database_url")
    @classmethod
    def check_database_url(cls, value: SecretStr) -> SecretStr:
        try:
            url = make_url(value.get_secret_value())
        except ArgumentError:
            raise ValueError(
                "DATABASE_URL deve ser uma URL PostgreSQL válida"
            ) from None
        if url.drivername != "postgresql+psycopg" or not url.database:
            raise ValueError("Use postgresql+psycopg e informe o banco na DATABASE_URL")
        return value

    @field_validator("jwt_secret")
    @classmethod
    def check_jwt_secret(cls, value: SecretStr) -> SecretStr:
        secret = value.get_secret_value()
        if (
            len(secret.encode("utf-8")) < 32
            or secret == "substitua-por-uma-chave-local"
        ):
            raise ValueError("Gere uma chave JWT própria com pelo menos 32 bytes")
        return value
