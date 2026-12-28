"""Escopo autorizado e definições comuns dos indicadores."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from raizes.application.errors import BusinessError, PermissionDenied
from raizes.application.operations import require_resource
from raizes.domain.commerce import Channel
from raizes.domain.identity import Role

MIN_PROCESSING_SAMPLE = 5


def resolve_scope(store, actor, scope, unit_id):
    if actor.role not in {Role.ADMIN, Role.MANAGER}:
        raise PermissionDenied
    if scope == "REDE":
        if actor.role != Role.ADMIN:
            raise PermissionDenied
        if unit_id is not None:
            raise BusinessError(
                422, "FILTROS_INCOMPATIVEIS", "Escopo REDE dispensa unidadeId."
            )
        return None
    if actor.role == Role.MANAGER and unit_id is None:
        unit_id = actor.unit_id
    if scope == "UNIDADE" and unit_id is None:
        raise BusinessError(
            422, "FILTROS_INCOMPATIVEIS", "Informe unidadeId para o escopo UNIDADE."
        )
    if unit_id is not None and not actor.can_access_unit(unit_id):
        raise BusinessError(404, "RECURSO_NAO_ENCONTRADO", "Recurso não encontrado.")
    if unit_id is not None:
        require_resource(store.unit(unit_id))
    return unit_id


@dataclass(frozen=True, slots=True)
class Period:
    start: datetime
    end: datetime
    unit_id: UUID | None
    channel: Channel | None

    @classmethod
    def validated(cls, start, end, unit_id, channel):
        start, end = start.astimezone(UTC), end.astimezone(UTC)
        if end <= start or end - start > timedelta(days=366):
            raise BusinessError(
                422,
                "PERIODO_INVALIDO",
                "Use início anterior ao fim com janela de até 366 dias.",
            )
        return cls(start, end, unit_id, channel)


def decimal_string(value):
    return str(Decimal(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def percent(numerator, denominator):
    return (
        decimal_string(Decimal(numerator) * 100 / denominator) if denominator else None
    )
