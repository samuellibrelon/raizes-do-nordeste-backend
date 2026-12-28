"""Contrato de solicitação ou retomada de pagamento mock."""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Request
from pydantic import BaseModel

from raizes.api.commerce_shared import Db, IdempotencyKey, operation
from raizes.api.errors import error_docs
from raizes.api.orders import Actor
from raizes.domain.commerce import OrderStatus

router = APIRouter(prefix="/api/v1/pedidos", tags=["Pagamentos"])


class PaymentResponse(BaseModel):
    id: UUID
    pedidoId: UUID
    numeroTentativa: int
    resultado: Literal["APROVADO", "RECUSADO", "NAO_PROCESSADO"]
    statusPedido: OrderStatus
    podeTentarNovamente: bool


@router.post(
    "/{pedidoId}/pagamentos",
    status_code=201,
    response_model=PaymentResponse,
    responses=error_docs(401, 403, 404, 409, 422, 500, 503, 504),
)
def pay(pedidoId: UUID, request: Request, store: Db, actor: Actor, key: IdempotencyKey):
    """Solicita ou retoma o pagamento mock pela chave de idempotência."""
    return request.app.state.payments.request_payment(
        operation(request, store, actor), pedidoId, key
    )
