"""Dependências HTTP compartilhadas pelo núcleo."""

from datetime import datetime
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Header, Query, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from raizes.api.identity import db_session
from raizes.application.operations import Operation
from raizes.infrastructure.commerce_store import CommerceStore


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Page[T](BaseModel):
    items: list[T]
    page: int
    limit: int
    total: int


class AuditResponse(BaseModel):
    id: UUID
    unidadeId: UUID | None
    recursoId: UUID | None
    tipoRecurso: str
    acao: str
    resultado: str
    requestId: UUID
    ocorreuEm: datetime


class Pagination:
    def __init__(
        self,
        page: Annotated[int, Query(ge=1, le=100000)] = 1,
        limit: Annotated[int, Query(ge=1, le=100)] = 20,
    ):
        self.page = page
        self.limit = limit

    def page_of(self, items, total):
        return {"items": items, "page": self.page, "limit": self.limit, "total": total}


def store_for(session: Annotated[Session, Depends(db_session)]) -> CommerceStore:
    return CommerceStore(session)


def operation(request: Request, store: CommerceStore, actor):
    return Operation(store, UUID(request.state.request_id), actor)


Db = Annotated[CommerceStore, Depends(store_for)]
Paging = Annotated[Pagination, Depends(Pagination)]
IdempotencyKey = Annotated[
    str, Header(alias="Idempotency-Key", pattern=r"^[!-~]{1,128}$")
]
Name = Annotated[str, Field(min_length=1, max_length=120, pattern=r"^[^\x00]+$")]
Quantity = Annotated[int, Field(strict=True, gt=0, le=100000)]
Price = Annotated[Decimal, Field(gt=0, max_digits=10, decimal_places=2)]
