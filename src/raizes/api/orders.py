"""Operações HTTP de pedidos e histórico de estados."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict, Field, model_validator

from raizes.api.commerce_shared import (
    Db,
    IdempotencyKey,
    Input,
    Page,
    Paging,
    Quantity,
    operation,
)
from raizes.api.errors import error_docs
from raizes.api.identity import current_principal
from raizes.application import orders
from raizes.application.operations import require_resource
from raizes.domain.commerce import Channel, OrderStatus
from raizes.domain.identity import Principal

router = APIRouter(prefix="/api/v1/pedidos", tags=["Pedidos"])
Actor = Annotated[Principal, Depends(current_principal)]
ERRORS = error_docs(401, 403, 404, 409, 422, 500, 503)


class OrderItemInput(Input):
    produtoId: UUID
    quantidade: Quantity


class OrderInput(Input):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "unidadeId": "00000000-0000-4000-8000-000000000001",
                    "canalPedido": "APP",
                    "itens": [
                        {
                            "produtoId": "00000000-0000-4000-8000-000000000002",
                            "quantidade": 2,
                        }
                    ],
                }
            ]
        }
    )

    unidadeId: UUID
    canalPedido: Channel
    itens: Annotated[list[OrderItemInput], Field(min_length=1, max_length=100)]

    @model_validator(mode="after")
    def distinct_items(self):
        if len({item.produtoId for item in self.itens}) != len(self.itens):
            raise ValueError("Cada produto pode aparecer uma única vez.")
        return self


class KitchenItem(BaseModel):
    produtoId: UUID
    quantidade: int


class OrderItem(KitchenItem):
    precoUnitario: str


class KitchenOrder(BaseModel):
    id: UUID
    unidadeId: UUID
    canalPedido: Channel
    status: OrderStatus
    itens: list[KitchenItem]


class OrderResponse(KitchenOrder):
    clienteId: UUID | None = None
    total: str
    itens: list[OrderItem]
    createdAt: datetime
    expiraEm: datetime


class StatusInput(Input):
    status: Literal[OrderStatus.PREPARING, OrderStatus.READY, OrderStatus.DELIVERED]


class CancelInput(Input):
    motivo: Literal["DESISTENCIA", "SOLICITACAO_OPERACIONAL"]


class CancelResponse(BaseModel):
    pedidoId: UUID
    status: OrderStatus
    motivo: str


class HistoryResponse(BaseModel):
    de: OrderStatus | None
    para: OrderStatus
    motivo: str
    ocorreuEm: datetime


@router.post(
    "",
    status_code=201,
    response_model=OrderResponse,
    response_model_exclude_unset=True,
    responses=ERRORS,
)
def create_order(
    body: OrderInput, request: Request, store: Db, actor: Actor, key: IdempotencyKey
):
    """Valida a oferta local e cria o pedido com reserva e preço histórico."""
    return orders.create_order(
        operation(request, store, actor),
        body.unidadeId,
        body.canalPedido,
        [(item.produtoId, item.quantidade) for item in body.itens],
        key,
        request.app.state.clock,
        request.app.state.settings.stock_reservation_minutes,
    )


@router.get(
    "",
    response_model=Page[OrderResponse | KitchenOrder],
    response_model_exclude_unset=True,
    responses=ERRORS,
)
def list_orders(
    store: Db,
    paging: Paging,
    actor: Actor,
    canalPedido: Channel | None = None,
    status: OrderStatus | None = None,
    unidadeId: UUID | None = None,
):
    """Consulta pedidos visíveis, com filtros de canal, status e unidade."""
    rows, total = orders.orders_page(
        store,
        actor,
        paging.page,
        paging.limit,
        channel=canalPedido,
        status=status,
        unit_id=unidadeId,
    )
    return paging.page_of(rows, total)


@router.get(
    "/{pedidoId}",
    response_model=OrderResponse | KitchenOrder,
    response_model_exclude_unset=True,
    responses=ERRORS,
)
def read_order(pedidoId: UUID, store: Db, actor: Actor):
    """Consulta um pedido visível à identidade autenticada."""
    order = require_resource(store.order(pedidoId, actor))
    return orders.order_view(order, store.items([pedidoId]), actor)


@router.get(
    "/{pedidoId}/historico", response_model=Page[HistoryResponse], responses=ERRORS
)
def history(pedidoId: UUID, store: Db, actor: Actor, paging: Paging):
    """Lista as transições registradas em um pedido visível."""
    require_resource(store.order(pedidoId, actor))
    rows, total = store.history(pedidoId, paging.page, paging.limit)
    return paging.page_of(
        [
            {
                "de": row.from_status,
                "para": row.to_status,
                "motivo": row.reason,
                "ocorreuEm": row.occurred_at,
            }
            for row in rows
        ],
        total,
    )


@router.patch(
    "/{pedidoId}/status",
    response_model=OrderResponse | KitchenOrder,
    response_model_exclude_unset=True,
    responses=ERRORS,
)
def status(
    pedidoId: UUID, body: StatusInput, request: Request, store: Db, actor: Actor
):
    """Registra o avanço autorizado de preparo ou entrega."""
    return orders.change_status(
        operation(request, store, actor),
        pedidoId,
        body.status,
        request.app.state.loyalty_policy,
    )


@router.post(
    "/{pedidoId}/cancelamentos",
    status_code=201,
    response_model=CancelResponse,
    responses=ERRORS,
)
def cancel(
    pedidoId: UUID, body: CancelInput, request: Request, store: Db, actor: Actor
):
    """Cancela pedido pendente elegível e libera sua reserva em uma transação."""
    return orders.cancel_order(
        operation(request, store, actor),
        pedidoId,
        body.motivo,
        request.app.state.clock(),
    )
