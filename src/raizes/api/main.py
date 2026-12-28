"""Composição da API FastAPI e checagens de saúde."""

import asyncio
from contextlib import asynccontextmanager
from datetime import UTC, datetime

from fastapi import FastAPI, Request
from pydantic import BaseModel
from sqlalchemy import Engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker

from raizes.api.catalog import router as catalog_router
from raizes.api.errors import error_docs, error_response, register_error_handlers
from raizes.api.identity import router
from raizes.api.indicators import router as indicators_router
from raizes.api.loyalty import router as loyalty_router
from raizes.api.openapi_examples import register_examples
from raizes.api.orders import router as order_router
from raizes.api.payments import router as payment_router
from raizes.api.reconciliation import reconcile_periodically
from raizes.api.telemetry import configure_logging, observe_request
from raizes.application.payments import Payments
from raizes.config import Settings
from raizes.domain.loyalty import LoyaltyPolicy
from raizes.infrastructure.database import build_engine
from raizes.infrastructure.mock_gateway import DEMO_SCENARIOS, PostgresMockGateway
from raizes.infrastructure.operational_reports import OperationalReports
from raizes.infrastructure.security import AccessTokens, ArgonPasswords


class HealthResponse(BaseModel):
    status: str = "ok"


def create_app(
    settings: Settings | None = None,
    *,
    engine: Engine | None = None,
    clock=None,
    start_reconciler: bool = True,
) -> FastAPI:
    settings = settings or Settings()
    database = engine if engine is not None else build_engine(settings.database_url)
    now = clock or (lambda: datetime.now(UTC))
    sessions = sessionmaker(database)
    gateway = PostgresMockGateway(sessions, now)
    payments = Payments(
        sessions,
        gateway,
        now,
        settings.payment_reconciliation_grace_seconds,
        DEMO_SCENARIOS,
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        stopping = asyncio.Event()
        worker = (
            asyncio.create_task(
                reconcile_periodically(
                    payments,
                    stopping,
                    settings.payment_reconciliation_interval_seconds,
                )
            )
            if start_reconciler
            else None
        )
        try:
            yield
        finally:
            stopping.set()
            if worker is not None:
                await worker
            if engine is None:
                database.dispose()

    app = FastAPI(title="Raízes do Nordeste", version="0.1.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.loyalty_policy = LoyaltyPolicy(
        settings.loyalty_notice_version,
        settings.loyalty_points_per_real,
        settings.loyalty_redemption_cost,
    )
    app.state.reporting = OperationalReports(database)
    app.state.clock = now
    app.state.session_factory = sessions
    app.state.payments = payments
    app.state.passwords = ArgonPasswords()
    app.state.tokens = AccessTokens(
        settings.jwt_secret.get_secret_value(), settings.jwt_access_token_minutes
    )
    configure_logging()
    app.middleware("http")(observe_request)
    register_error_handlers(app)
    app.include_router(router)
    app.include_router(catalog_router)
    app.include_router(order_router)
    app.include_router(payment_router)
    app.include_router(loyalty_router)
    app.include_router(indicators_router)

    @app.get("/health/live", response_model=HealthResponse, tags=["Saúde"])
    def live() -> HealthResponse:
        """Confirma que o processo HTTP responde."""
        return HealthResponse()

    @app.get(
        "/health/ready",
        response_model=HealthResponse,
        tags=["Saúde"],
        responses=error_docs(503),
    )
    def ready(request: Request):
        """Verifica o acesso ao banco e às tabelas da fundação."""
        try:
            with database.connect() as connection:
                schema_ready = connection.scalar(
                    text(
                        "SELECT to_regclass('principals') IS NOT NULL AND to_regclass('orders') IS NOT NULL "
                        "AND to_regclass('mock_gateway_outcomes') IS NOT NULL "
                        "AND to_regclass('consent_events') IS NOT NULL AND to_regclass('loyalty_entries') IS NOT NULL"
                    )
                )
        except SQLAlchemyError:
            schema_ready = False
        if not schema_ready:
            return error_response(
                request,
                503,
                "BANCO_INDISPONIVEL",
                "Banco de dados ainda não está pronto.",
            )
        return HealthResponse()

    register_examples(app)
    return app
