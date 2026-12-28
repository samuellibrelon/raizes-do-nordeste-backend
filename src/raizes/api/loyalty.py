"""Rotas próprias de consentimento, saldo, histórico e resgate."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from raizes.api.commerce_shared import (
    Db,
    IdempotencyKey,
    Input,
    Page,
    Paging,
    operation,
)
from raizes.api.errors import error_docs
from raizes.api.identity import require_roles
from raizes.application import loyalty
from raizes.domain.identity import Principal, Role
from raizes.domain.loyalty import BENEFIT, PURPOSE, ConsentState, Decision

router = APIRouter(prefix="/api/v1")
Customer = Annotated[Principal, Depends(require_roles(Role.CUSTOMER))]
ERRORS = error_docs(401, 403, 409, 422, 500, 503)


class ConsentInput(Input):
    finalidade: Literal[PURPOSE]
    decisao: Decision
    versaoAviso: Annotated[str | None, Field(max_length=32)] = None


class ConsentEvent(BaseModel):
    id: UUID
    finalidade: Literal[PURPOSE]
    versaoAviso: str
    decisao: Decision
    ocorreuEm: datetime


class CurrentConsent(BaseModel):
    finalidade: Literal[PURPOSE]
    estado: ConsentState
    versaoVigente: str
    aviso: str
    ultimoEvento: ConsentEvent | None


class Balance(BaseModel):
    saldo: int
    participante: bool
    custoResgate: int
    beneficio: Literal[BENEFIT]


class PointsEntry(BaseModel):
    id: UUID
    tipo: Literal["CREDITO", "RESGATE"]
    pontos: int
    pedidoId: UUID | None
    beneficio: Literal[BENEFIT] | None
    ocorreuEm: datetime


class Redemption(Input):
    beneficio: Literal[BENEFIT]


class RedemptionResult(PointsEntry):
    saldoAposResgate: int


@router.get(
    "/usuarios/me/consentimentos/atual",
    response_model=CurrentConsent,
    tags=["Privacidade"],
    responses=ERRORS,
)
def consent_state(request: Request, store: Db, actor: Customer):
    """Consulta o aviso vigente e o estado da adesão do próprio cliente."""
    return loyalty.consent_current(
        operation(request, store, actor), request.app.state.loyalty_policy
    )


@router.get(
    "/usuarios/me/consentimentos",
    response_model=Page[ConsentEvent],
    tags=["Privacidade"],
    responses=ERRORS,
)
def consents(request: Request, store: Db, actor: Customer, paging: Paging):
    """Lista concessões e revogações do cliente autenticado."""
    items, total = loyalty.consent_history(
        operation(request, store, actor), paging.page, paging.limit
    )
    return paging.page_of(items, total)


@router.post(
    "/usuarios/me/consentimentos",
    response_model=ConsentEvent,
    status_code=201,
    tags=["Privacidade"],
    responses=ERRORS,
)
def change_consent(body: ConsentInput, request: Request, store: Db, actor: Customer):
    """Registra consentimento expresso ou revoga a autorização anterior."""
    return loyalty.change_consent(
        operation(request, store, actor),
        request.app.state.loyalty_policy,
        body.decisao,
        body.versaoAviso,
    )


@router.get(
    "/fidelidade/saldo", response_model=Balance, tags=["Fidelização"], responses=ERRORS
)
def balance(request: Request, store: Db, actor: Customer):
    """Consulta o saldo próprio e se o programa pode ser utilizado."""
    return loyalty.balance(
        operation(request, store, actor), request.app.state.loyalty_policy
    )


@router.get(
    "/fidelidade/movimentacoes",
    response_model=Page[PointsEntry],
    tags=["Fidelização"],
    responses=ERRORS,
)
def ledger(request: Request, store: Db, actor: Customer, paging: Paging):
    """Consulta histórico de créditos e resgates do próprio cliente."""
    items, total = loyalty.ledger(
        operation(request, store, actor), paging.page, paging.limit
    )
    return paging.page_of(items, total)


@router.post(
    "/fidelidade/resgates",
    response_model=RedemptionResult,
    status_code=201,
    tags=["Fidelização"],
    responses=ERRORS,
)
def redeem(
    body: Redemption, request: Request, store: Db, actor: Customer, key: IdempotencyKey
):
    """Resgata um benefício demonstrativo de forma idempotente."""
    return loyalty.redeem(
        operation(request, store, actor),
        request.app.state.loyalty_policy,
        key,
        body.beneficio,
    )
