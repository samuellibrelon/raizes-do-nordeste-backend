"""Identidade e escopo operacional usados pelos casos de uso."""

from dataclasses import dataclass, field
from enum import StrEnum
from uuid import UUID


class PrincipalKind(StrEnum):
    HUMAN = "HUMANO"
    DEVICE = "DISPOSITIVO"


class Role(StrEnum):
    ADMIN = "ADMIN_MATRIZ"
    MANAGER = "GERENTE"
    ATTENDANT = "ATENDENTE"
    KITCHEN = "COZINHA"
    CUSTOMER = "CLIENTE"


@dataclass(frozen=True, slots=True)
class Principal:
    id: UUID
    kind: PrincipalKind
    role: Role | None
    unit_id: UUID | None
    login: str = field(repr=False)
    password_hash: str = field(repr=False)
    active: bool = True

    def can_access_unit(self, unit_id: UUID) -> bool:
        return self.role == Role.ADMIN or self.unit_id == unit_id
