"""Contratos e rotas de unidades, catálogo, estoque e auditoria."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field

from raizes.api.commerce_shared import (
    AuditResponse,
    Db,
    IdempotencyKey,
    Input,
    Name,
    Page,
    Paging,
    Price,
    Quantity,
    operation,
)
from raizes.api.errors import error_docs
from raizes.api.identity import require_roles
from raizes.application import catalog
from raizes.application.operations import require_resource
from raizes.domain.identity import Principal, Role

router = APIRouter(prefix="/api/v1")
Admin = Annotated[Principal, Depends(require_roles(Role.ADMIN))]
Management = Annotated[Principal, Depends(require_roles(Role.ADMIN, Role.MANAGER))]


class UnitInput(Input):
    nome: Name
    regiao: Annotated[str, Field(min_length=1, max_length=60, pattern=r"^[^\x00]+$")]
    ativo: bool = True


class UnitResponse(UnitInput):
    id: UUID


class ProductEdit(Input):
    nome: Name
    ativo: bool = True


class ProductInput(ProductEdit):
    sku: Annotated[str, Field(pattern=r"^[A-Z0-9][A-Z0-9_-]{1,39}$")]


class ProductResponse(ProductInput):
    id: UUID


class OfferInput(Input):
    preco: Price
    ativo: bool = True


class OfferResponse(BaseModel):
    produtoId: UUID
    nome: str
    preco: str
    disponivel: bool


class OfferAdminResponse(OfferResponse):
    ativo: bool


class StockResponse(BaseModel):
    produtoId: UUID
    saldoFisico: int
    reservado: int
    disponivel: int


class Adjustment(Input):
    produtoId: UUID
    tipo: Literal["ENTRADA", "SAIDA"]
    quantidade: Quantity
    motivo: Literal["REPOSICAO", "INVENTARIO", "PERDA", "CORRECAO"]


class MovementResponse(BaseModel):
    id: UUID
    produtoId: UUID
    pedidoId: UUID | None
    tipo: str
    quantidade: int
    motivo: str | None
    ocorreuEm: datetime


class AdjustmentResponse(MovementResponse):
    disponivel: int


@router.get(
    "/unidades",
    response_model=Page[UnitResponse],
    tags=["Unidades"],
    responses=error_docs(422, 503),
)
def units(
    store: Db,
    paging: Paging,
    regiao: Annotated[str | None, Query(max_length=60, pattern=r"^[^\x00]*$")] = None,
):
    """Lista unidades ativas e permite filtrar por região."""
    rows, total = store.units(paging.page, paging.limit, regiao)
    return paging.page_of([catalog.unit_view(row) for row in rows], total)


@router.post(
    "/unidades",
    status_code=201,
    response_model=UnitResponse,
    tags=["Unidades"],
    responses=error_docs(401, 403, 422, 503),
)
def create_unit(body: UnitInput, request: Request, store: Db, actor: Admin):
    """Cadastra uma unidade da rede."""
    return catalog.write_unit(
        operation(request, store, actor), body.nome, body.regiao, body.ativo
    )


@router.put(
    "/unidades/{unidadeId}",
    response_model=UnitResponse,
    tags=["Unidades"],
    responses=error_docs(401, 403, 404, 422, 503),
)
def update_unit(
    unidadeId: UUID, body: UnitInput, request: Request, store: Db, actor: Admin
):
    """Atualiza os dados operacionais e ativa ou desativa a unidade."""
    return catalog.write_unit(
        operation(request, store, actor), body.nome, body.regiao, body.ativo, unidadeId
    )


@router.get(
    "/produtos",
    response_model=Page[ProductResponse],
    tags=["Catálogo"],
    responses=error_docs(401, 403, 422, 503),
)
def products(store: Db, paging: Paging, actor: Admin, ativo: bool | None = None):
    """Lista o catálogo central, inclusive produtos inativos."""
    rows, total = store.products(paging.page, paging.limit, ativo)
    return paging.page_of([catalog.product_view(row) for row in rows], total)


@router.post(
    "/produtos",
    status_code=201,
    response_model=ProductResponse,
    tags=["Catálogo"],
    responses=error_docs(401, 403, 409, 422, 503),
)
def create_product(body: ProductInput, request: Request, store: Db, actor: Admin):
    """Cria um produto global identificado por SKU."""
    return catalog.create_product(
        operation(request, store, actor), body.sku, body.nome, body.ativo
    )


@router.put(
    "/produtos/{produtoId}",
    response_model=ProductResponse,
    tags=["Catálogo"],
    responses=error_docs(401, 403, 404, 422, 503),
)
def update_product(
    produtoId: UUID, body: ProductEdit, request: Request, store: Db, actor: Admin
):
    """Altera nome e ativação sem modificar o SKU nem pedidos históricos."""
    return catalog.update_product(
        operation(request, store, actor), produtoId, body.nome, body.ativo
    )


@router.get(
    "/unidades/{unidadeId}/cardapio",
    response_model=Page[OfferResponse],
    tags=["Catálogo"],
    responses=error_docs(404, 422, 503),
)
def menu(unidadeId: UUID, store: Db, paging: Paging, disponivel: bool | None = None):
    """Consulta ofertas ativas, preços locais e disponibilidade de estoque."""
    catalog.active_unit(store, unidadeId)
    rows, total = store.menu(unidadeId, paging.page, paging.limit, disponivel)
    return paging.page_of([catalog.offer_view(*row) for row in rows], total)


@router.put(
    "/unidades/{unidadeId}/cardapio/{produtoId}",
    response_model=OfferAdminResponse,
    tags=["Catálogo"],
    responses=error_docs(401, 403, 404, 422, 503),
)
def upsert_offer(
    unidadeId: UUID,
    produtoId: UUID,
    body: OfferInput,
    request: Request,
    store: Db,
    actor: Management,
):
    """Configura preço e disponibilidade da oferta nesta unidade."""
    return catalog.write_offer(
        operation(request, store, actor), unidadeId, produtoId, body.preco, body.ativo
    )


@router.get(
    "/unidades/{unidadeId}/estoques",
    response_model=Page[StockResponse],
    tags=["Estoque"],
    responses=error_docs(401, 403, 404, 422, 503),
)
def stocks(
    unidadeId: UUID,
    request: Request,
    store: Db,
    paging: Paging,
    actor: Management,
    produtoId: UUID | None = None,
):
    """Consulta saldo físico, reservado e disponível na unidade."""
    operation(request, store, actor).require_unit_scope(unidadeId)
    require_resource(store.unit(unidadeId))
    rows, total = store.stocks(unidadeId, paging.page, paging.limit, produtoId)
    return paging.page_of([catalog.stock_view(row) for row in rows], total)


@router.get(
    "/unidades/{unidadeId}/estoques/movimentacoes",
    response_model=Page[MovementResponse],
    tags=["Estoque"],
    responses=error_docs(401, 403, 404, 422, 503),
)
def movements(
    unidadeId: UUID,
    request: Request,
    store: Db,
    paging: Paging,
    actor: Management,
    produtoId: UUID | None = None,
):
    """Lista entradas, saídas, reservas, liberações e baixas da unidade."""
    operation(request, store, actor).require_unit_scope(unidadeId)
    require_resource(store.unit(unidadeId))
    rows, total = store.movements(unidadeId, paging.page, paging.limit, produtoId)
    return paging.page_of([catalog.movement_view(row) for row in rows], total)


@router.post(
    "/unidades/{unidadeId}/estoques/movimentacoes",
    status_code=201,
    response_model=AdjustmentResponse,
    tags=["Estoque"],
    responses=error_docs(401, 403, 404, 409, 422, 503),
)
def adjust(
    unidadeId: UUID,
    body: Adjustment,
    request: Request,
    store: Db,
    actor: Management,
    key: IdempotencyKey,
):
    """Registra entrada ou saída manual com chave de idempotência."""
    return catalog.adjust_stock(
        operation(request, store, actor),
        unidadeId,
        body.produtoId,
        body.tipo,
        body.quantidade,
        body.motivo,
        key,
    )


@router.get(
    "/auditorias",
    response_model=Page[AuditResponse],
    tags=["Auditoria"],
    responses=error_docs(401, 403, 422, 503),
)
def audits(
    request: Request,
    store: Db,
    paging: Paging,
    actor: Management,
    unidadeId: UUID | None = None,
    recursoId: UUID | None = None,
    acao: Annotated[str | None, Query(max_length=40, pattern=r"^[^\x00]*$")] = None,
):
    """Consulta eventos permitidos e registra o acesso à auditoria."""
    rows, total = store.audits(
        actor, paging.page, paging.limit, unidadeId, recursoId, acao
    )
    body = paging.page_of(
        [
            {
                "id": row.id,
                "unidadeId": row.unit_id,
                "recursoId": row.resource_id,
                "tipoRecurso": row.resource_type,
                "acao": row.action,
                "resultado": row.result,
                "requestId": row.request_id,
                "ocorreuEm": row.occurred_at,
            }
            for row in rows
        ],
        total,
    )
    scope = actor.unit_id or unidadeId
    if scope is not None and store.unit(scope) is None:
        scope = None
    operation(request, store, actor).audit(
        "CONSULTAR_AUDITORIA", "AUDITORIA", recursoId, scope
    )
    store.commit()
    return body
