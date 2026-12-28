"""Política demonstrativa de consentimento e fidelidade."""

from dataclasses import dataclass
from decimal import ROUND_FLOOR, Decimal
from enum import StrEnum

PURPOSE = "FIDELIZACAO"
BENEFIT = "BENEFICIO_DEMONSTRATIVO"
NOTICE = (
    "Ao aderir, você autoriza o vínculo entre sua conta, seus pedidos entregues e os lançamentos "
    "do programa de pontos para calcular créditos, consultar saldo e resgatar o benefício de demonstração. "
    "A adesão é opcional. Você pode revogar a qualquer momento e continuar comprando e consultando seu histórico."
)


class Decision(StrEnum):
    GRANT = "CONCEDER"
    REVOKE = "REVOGAR"


class ConsentState(StrEnum):
    MISSING = "SEM_REGISTRO"
    ACTIVE = "ATIVO"
    REVOKED = "REVOGADO"
    OUTDATED = "DESATUALIZADO"


@dataclass(frozen=True, slots=True)
class LoyaltyPolicy:
    notice_version: str
    points_per_real: int
    redemption_cost: int

    def credit(self, total: Decimal) -> int:
        return int(total.to_integral_value(rounding=ROUND_FLOOR)) * self.points_per_real

    def consent_state(self, version: str | None, decision: str | None) -> ConsentState:
        if decision is None:
            return ConsentState.MISSING
        if decision == Decision.REVOKE:
            return ConsentState.REVOKED
        if version != self.notice_version:
            return ConsentState.OUTDATED
        return ConsentState.ACTIVE
