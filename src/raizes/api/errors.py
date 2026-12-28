"""Contrato comum das falhas HTTP da API."""

from datetime import UTC, datetime

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException

from raizes.application.errors import (
    AccountUnavailable,
    AuthenticationRequired,
    BusinessError,
    InvalidCredentials,
    PermissionDenied,
)


class ErrorDetail(BaseModel):
    field: str
    issue: str


class ErrorResponse(BaseModel):
    error: str
    message: str
    details: list[ErrorDetail]
    timestamp: datetime
    path: str
    requestId: str


def error_response(
    request: Request,
    status: int,
    code: str,
    message: str,
    *,
    details: list[ErrorDetail] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    body = ErrorResponse(
        error=code,
        message=message,
        details=details or [],
        timestamp=datetime.now(UTC),
        path=request.url.path,
        requestId=request.state.request_id,
    )
    return JSONResponse(
        body.model_dump(mode="json"), status_code=status, headers=headers
    )


def error_docs(*statuses: int) -> dict:
    return {status: {"model": ErrorResponse} for status in statuses}


def register_error_handlers(app: FastAPI) -> None:
    failures = {
        AuthenticationRequired: (401, "NAO_AUTENTICADO", "Autenticação necessária."),
        InvalidCredentials: (
            401,
            "CREDENCIAIS_INVALIDAS",
            "E-mail ou senha inválidos.",
        ),
        PermissionDenied: (
            403,
            "SEM_PERMISSAO",
            "Operação não permitida para esta identidade.",
        ),
        AccountUnavailable: (
            409,
            "CONTA_INDISPONIVEL",
            "Não foi possível criar a conta.",
        ),
    }

    async def application_error(request: Request, exc: Exception) -> JSONResponse:
        status, code, message = failures[type(exc)]
        headers = {"WWW-Authenticate": "Bearer"} if status == 401 else None
        return error_response(request, status, code, message, headers=headers)

    for kind in failures:
        app.add_exception_handler(kind, application_error)

    @app.exception_handler(BusinessError)
    async def business_error(request: Request, exc: BusinessError) -> JSONResponse:
        return error_response(request, exc.status, exc.code, exc.message)

    @app.exception_handler(RequestValidationError)
    async def validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        known_fields = {
            "email",
            "senha",
            "body",
            "itens",
            "produtoId",
            "unidadeId",
            "pedidoId",
            "canalPedido",
            "quantidade",
            "status",
            "motivo",
            "tipo",
            "page",
            "limit",
            "preco",
            "ativo",
            "nome",
            "sku",
            "regiao",
            "recursoId",
            "acao",
            "disponivel",
            "finalidade",
            "versaoAviso",
            "decisao",
            "beneficio",
            "inicio",
            "fim",
            "escopo",
            "limiar",
            "situacao",
            "Idempotency-Key",
            "idempotency-key",
        }
        details = []
        for item in exc.errors():
            location = item["loc"]
            field = ""
            for fragment in location[1:]:
                if isinstance(fragment, int):
                    field += f"[{fragment}]"
                elif fragment in known_fields:
                    field += ("." if field else "") + fragment
            issue = (
                "Campo obrigatório." if item["type"] == "missing" else "Valor inválido."
            )
            details.append(ErrorDetail(field=field or "body", issue=issue))
        return error_response(
            request,
            422,
            "CAMPO_INVALIDO",
            "Verifique os campos informados.",
            details=details,
        )

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException) -> JSONResponse:
        code, message = {
            404: ("RECURSO_NAO_ENCONTRADO", "Recurso não encontrado."),
            405: ("METODO_NAO_PERMITIDO", "Método não permitido."),
        }.get(
            exc.status_code, ("ERRO_HTTP", "Não foi possível concluir a solicitação.")
        )
        return error_response(
            request, exc.status_code, code, message, headers=exc.headers
        )
