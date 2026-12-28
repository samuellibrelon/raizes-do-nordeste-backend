"""Indicadores de matriz e unidade sem projeções de titulares."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from pydantic import AwareDatetime, BaseModel

from raizes.api.commerce_shared import Db, Page, Paging
from raizes.api.errors import error_docs
from raizes.api.identity import require_roles
from raizes.application.indicators import Period, resolve_scope
from raizes.domain.commerce import AttemptStatus, Channel, OrderStatus
from raizes.domain.identity import Principal, Role

router = APIRouter(prefix="/api/v1/indicadores", tags=["Indicadores operacionais"])
Management = Annotated[Principal, Depends(require_roles(Role.ADMIN, Role.MANAGER))]
Scope = Literal["REDE", "UNIDADE"]
StockState = Literal["INDISPONIVEL", "CRITICO", "DISPONIVEL"]
ERRORS = error_docs(401, 403, 404, 422, 500, 503)


class ChannelSummary(BaseModel):
    canalPedido: Channel
    pedidos: int
    participacaoPct: str | None
    vendasConcluidas: int
    valorVendasConcluidas: str


class ProductSummary(BaseModel):
    produtoId: UUID
    nome: str
    quantidade: int
    valorVendasConcluidas: str


class PaymentSummary(BaseModel):
    tentativas: int
    aprovadas: int
    recusadas: int
    porEstadoTentativa: dict[AttemptStatus, int]
    taxaRecusaPct: str | None
    eventosTimeout: int
    eventosIndisponibilidade: int


class OperationSummary(BaseModel):
    escopo: Scope
    unidadeId: UUID | None
    inicio: datetime
    fim: datetime
    canalPedido: Channel | None
    pedidos: int
    vendasConcluidas: int
    valorVendasConcluidas: str
    ticketMedio: str | None
    porStatus: dict[OrderStatus, int]
    porCanal: list[ChannelSummary]
    cancelados: int
    taxaCancelamentoPct: str | None
    tempoMedioProcessamentoSegundos: str | None
    amostraTempoProcessamento: int
    amostraMinimaTempoProcessamento: int
    produtosMaisVendidos: list[ProductSummary]
    pagamentos: PaymentSummary


class StockItem(BaseModel):
    unidadeId: UUID
    produtoId: UUID
    nome: str
    saldoFisico: int
    reservado: int
    disponivel: int
    situacao: StockState


class InventorySummary(Page[StockItem]):
    escopo: Scope
    unidadeId: UUID | None
    produtoId: UUID | None
    observadoEm: datetime
    limiar: int
    situacao: StockState | None
    ofertas: int
    ofertasIndisponiveis: int
    ofertasCriticas: int
    saldoFisico: int
    reservado: int
    disponivel: int


@router.get("/operacao", response_model=OperationSummary, responses=ERRORS)
def operations(
    request: Request,
    store: Db,
    actor: Management,
    inicio: AwareDatetime,
    fim: AwareDatetime,
    escopo: Scope | None = None,
    unidadeId: UUID | None = None,
    canalPedido: Channel | None = None,
):
    """Agrega pedidos, entregas, canais e pagamentos no intervalo [início, fim)."""
    unit_id = resolve_scope(store, actor, escopo, unidadeId)
    period = Period.validated(inicio, fim, unit_id, canalPedido)
    return request.app.state.reporting.operations(period)


@router.get("/estoque", response_model=InventorySummary, responses=ERRORS)
def inventory(
    request: Request,
    store: Db,
    actor: Management,
    paging: Paging,
    escopo: Scope | None = None,
    unidadeId: UUID | None = None,
    produtoId: UUID | None = None,
    limiar: Annotated[int | None, Query(ge=0, le=100000)] = None,
    situacao: StockState | None = None,
):
    """Consulta a posição atual dos saldos e classifica ofertas indisponíveis e críticas."""
    unit_id = resolve_scope(store, actor, escopo, unidadeId)
    threshold = (
        request.app.state.settings.stock_low_threshold if limiar is None else limiar
    )
    return request.app.state.reporting.inventory(
        unit_id, produtoId, threshold, situacao, paging.page, paging.limit
    )
