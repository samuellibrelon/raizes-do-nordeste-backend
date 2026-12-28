"""Rotas e guardas de autenticação e autorização da fundação."""

from collections.abc import Iterator
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr
from sqlalchemy.orm import Session

from raizes.api.errors import error_docs
from raizes.application.errors import AuthenticationRequired, PermissionDenied
from raizes.application.identity import (
    authenticate,
    register_customer,
    resolve_principal,
)
from raizes.application.operations import Operation
from raizes.domain.identity import Principal, Role
from raizes.infrastructure.commerce_store import CommerceStore
from raizes.infrastructure.principals import SqlPrincipalStore

router = APIRouter(prefix="/api/v1")
bearer = HTTPBearer(auto_error=False)


class LoginBody(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [
                {"email": "cliente@example.com", "senha": "use-a-senha-do-seed"}
            ]
        },
    )

    email: Annotated[EmailStr, Field(max_length=254)]
    senha: Annotated[SecretStr, Field(min_length=1, max_length=128)]


class SignupBody(LoginBody):
    senha: Annotated[SecretStr, Field(min_length=12, max_length=128)]


class CustomerResponse(BaseModel):
    id: UUID
    perfil: Literal[Role.CUSTOMER] = Role.CUSTOMER


class TokenResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "accessToken": "token-sintetico",
                    "tokenType": "Bearer",
                    "expiresIn": 1800,
                }
            ]
        }
    )

    accessToken: str
    tokenType: Literal["Bearer"] = "Bearer"
    expiresIn: int


class ProfileResponse(BaseModel):
    id: UUID
    perfil: Role
    unidadeId: UUID | None


def db_session(request: Request) -> Iterator[Session]:
    with request.app.state.session_factory() as session:
        yield session


def current_principal(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    session: Annotated[Session, Depends(db_session)],
) -> Principal:
    if credentials is None:
        raise AuthenticationRequired
    subject = request.app.state.tokens.subject(credentials.credentials)
    return resolve_principal(SqlPrincipalStore(session), subject)


def require_roles(*roles: Role):
    def require(
        principal: Annotated[Principal, Depends(current_principal)],
    ) -> Principal:
        if principal.role not in roles:
            raise PermissionDenied
        return principal

    return require


@router.post(
    "/usuarios",
    status_code=201,
    response_model=CustomerResponse,
    tags=["Usuários"],
    responses=error_docs(409, 422, 500, 503),
)
def signup(
    body: SignupBody, request: Request, session: Annotated[Session, Depends(db_session)]
):
    """Cria uma conta com perfil de cliente."""
    principal = register_customer(
        SqlPrincipalStore(session),
        request.app.state.passwords,
        body.email,
        body.senha.get_secret_value(),
    )
    return CustomerResponse(id=principal.id)


@router.post(
    "/auth/login",
    response_model=TokenResponse,
    tags=["Autenticação"],
    responses=error_docs(401, 422, 500, 503),
)
def login(
    body: LoginBody, request: Request, session: Annotated[Session, Depends(db_session)]
):
    """Emite um token para uma identidade ativa."""
    principal = authenticate(
        SqlPrincipalStore(session),
        request.app.state.passwords,
        body.email,
        body.senha.get_secret_value(),
    )
    tokens = request.app.state.tokens
    return TokenResponse(
        accessToken=tokens.issue(principal.id),
        expiresIn=int(tokens.lifetime.total_seconds()),
    )


@router.get(
    "/usuarios/me",
    response_model=ProfileResponse,
    tags=["Usuários"],
    responses=error_docs(401, 403, 500, 503),
)
def profile(
    principal: Annotated[Principal, Depends(require_roles(*Role))],
    request: Request,
    session: Annotated[Session, Depends(db_session)],
):
    """Retorna perfil e unidade da identidade humana autenticada."""
    op = Operation(CommerceStore(session), UUID(request.state.request_id), principal)
    op.audit("CONSULTAR_PERFIL", "IDENTIDADE", principal.id, principal.unit_id)
    op.store.commit()
    return ProfileResponse(
        id=principal.id, perfil=principal.role, unidadeId=principal.unit_id
    )
