"""Logs JSON para o ciclo HTTP, com campos controlados."""

import json
import logging
from datetime import UTC, datetime
from time import monotonic
from uuid import uuid4

from fastapi import Request
from sqlalchemy.exc import OperationalError

from raizes.api.errors import error_response

logger = logging.getLogger("raizes.http")


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return json.dumps(
            {
                "timestamp": datetime.fromtimestamp(record.created, UTC).isoformat(),
                "level": record.levelname,
                "event": record.getMessage(),
                **getattr(record, "fields", {}),
            },
            ensure_ascii=False,
        )


def configure_logging() -> None:
    if logger.handlers:
        return
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False


async def observe_request(request: Request, call_next):
    started = monotonic()
    request.state.request_id = str(uuid4())
    try:
        response = await call_next(request)
    except OperationalError:
        response = error_response(
            request, 503, "BANCO_INDISPONIVEL", "Banco de dados indisponível."
        )
    except Exception:  # noqa: BLE001 - última barreira contra erros internos no HTTP.
        response = error_response(
            request, 500, "ERRO_INTERNO", "Erro interno ao processar a solicitação."
        )
    response.headers["X-Request-ID"] = request.state.request_id
    if request.url.path.startswith("/api/v1/"):
        response.headers["Cache-Control"] = "no-store"
    route = getattr(request.scope.get("route"), "path", None)
    if route is None and request.url.path in {"/docs", "/redoc", "/openapi.json"}:
        route = request.url.path
    logger.log(
        logging.ERROR if response.status_code >= 500 else logging.INFO,
        "http_request",
        extra={
            "fields": {
                "requestId": request.state.request_id,
                "method": request.method,
                "route": route or "unmatched",
                "status": response.status_code,
                "durationMs": round((monotonic() - started) * 1000, 2),
            },
        },
    )
    return response
