"""Gateway determinístico com decisão durável por referência."""

from sqlalchemy.dialects.postgresql import insert

from raizes.application.payments import Dispatch, GatewayFailure
from raizes.domain.commerce import AttemptStatus
from raizes.domain.demo import demo_id
from raizes.infrastructure.commerce_models import GatewayOutcomeRow

DEMO_SCENARIOS = {
    demo_id("principal", name): name
    for name in (
        "recusa-aprova",
        "duas-recusas",
        "timeout-antes",
        "timeout-depois",
        "indisponivel",
    )
}


class PostgresMockGateway:
    def __init__(self, sessions, clock):
        self.sessions = sessions
        self.clock = clock

    def _decide_once(self, reference, outcome):
        # Este commit é independente do pedido para simular perda de resposta após a decisão.
        with self.sessions.begin() as session:
            statement = insert(GatewayOutcomeRow).values(
                reference=reference, outcome=outcome
            )
            session.execute(
                statement.on_conflict_do_nothing(
                    index_elements=[GatewayOutcomeRow.reference]
                )
            )
            decided = session.get(GatewayOutcomeRow, reference)
            return AttemptStatus(decided.outcome)

    def request(self, dispatch: Dispatch) -> AttemptStatus:
        if self.clock() >= dispatch.reconcile_by:
            return self.resolve_or_close(dispatch.reference)
        if dispatch.fixture == "timeout-antes":
            raise GatewayFailure(timeout=True)
        if dispatch.fixture == "indisponivel" and dispatch.dispatch_number == 1:
            raise GatewayFailure(timeout=False)
        decline = dispatch.fixture == "duas-recusas" or (
            dispatch.fixture == "recusa-aprova" and dispatch.number == 1
        )
        outcome = self._decide_once(
            dispatch.reference,
            AttemptStatus.DECLINED if decline else AttemptStatus.APPROVED,
        )
        if dispatch.fixture == "timeout-depois" and dispatch.dispatch_number == 1:
            raise GatewayFailure(timeout=True)
        return outcome

    def lookup(self, reference):
        with self.sessions() as session:
            row = session.get(GatewayOutcomeRow, reference)
            return AttemptStatus(row.outcome) if row is not None else None

    def resolve_or_close(self, reference):
        return self._decide_once(reference, AttemptStatus.NOT_PROCESSED)
