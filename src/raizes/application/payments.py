"""Coordena tentativas, chamadas externas e finalização transacional."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Protocol
from uuid import UUID, uuid4

from raizes.application.errors import BusinessError, PermissionDenied, conflict
from raizes.application.operations import Operation, remember, require_resource
from raizes.application.orders import (
    cancel_waiting,
    close_reservations,
    record_transition,
)
from raizes.domain.commerce import OPEN_ATTEMPTS, AttemptStatus, Channel, OrderStatus
from raizes.domain.identity import PrincipalKind, Role
from raizes.infrastructure.commerce_models import PaymentEventRow, PaymentRow
from raizes.infrastructure.commerce_store import CommerceStore


class GatewayFailure(Exception):
    def __init__(self, *, timeout: bool):
        super().__init__("Falha técnica no gateway simulado")
        self.timeout = timeout


@dataclass(frozen=True, slots=True)
class Dispatch:
    order_id: UUID
    attempt_id: UUID
    reference: UUID
    number: int
    dispatch_number: int
    amount: Decimal
    reconcile_by: datetime
    fixture: str | None


class PaymentGateway(Protocol):
    def request(self, dispatch: Dispatch) -> AttemptStatus: ...
    def lookup(self, reference: UUID) -> AttemptStatus | None: ...
    def resolve_or_close(self, reference: UUID) -> AttemptStatus: ...


class Payments:
    def __init__(
        self, sessions, gateway: PaymentGateway, clock, grace_seconds: int, scenarios
    ):
        self.sessions = sessions
        self.gateway = gateway
        self.clock = clock
        self.grace = timedelta(seconds=grace_seconds)
        self.scenarios = scenarios

    def _event(self, op, attempt, order, kind, *, audit=False):
        op.store.add(
            PaymentEventRow(attempt_id=attempt.id, kind=kind, request_id=op.request_id)
        )
        if audit:
            op.audit(
                "RESULTADO_PAGAMENTO", "PEDIDO", order.id, order.unit_id, result=kind
            )

    def request_payment(self, op, order_id, key):
        actor = op.actor
        if (
            actor.role not in {Role.CUSTOMER, Role.ATTENDANT}
            and actor.kind != PrincipalKind.DEVICE
        ):
            raise PermissionDenied
        order = require_resource(op.store.order(order_id, actor, lock=True))
        if actor.role == Role.ATTENDANT and order.channel != Channel.BALCAO:
            raise PermissionDenied
        payload = [str(order_id)]
        record = op.idempotency("order_payment", key, payload, create=False)
        if record is not None and record.response_body is not None:
            return record.response_body
        if order.status != OrderStatus.WAITING:
            raise conflict(
                "TRANSICAO_INVALIDA", "O pedido não aceita pagamento neste estado."
            )
        now = self.clock()
        attempt = op.store.open_attempt(order_id)
        if now >= order.expires_at:
            if attempt is None:
                cancel_waiting(op, order, "RESERVA_EXPIRADA", now)
                op.store.commit()
            else:
                resume = record is not None and record.attempt_id == attempt.id
                op.store.commit()
                self.reconcile_order(order_id)
                if resume:
                    result = op.idempotency("order_payment", key, payload, create=False)
                    if result.response_body is not None:
                        return result.response_body
            raise conflict(
                "RESERVA_EXPIRADA", "O prazo para solicitar pagamento terminou."
            )
        if attempt is not None and (record is None or record.attempt_id != attempt.id):
            raise conflict(
                "OPERACAO_EM_ANDAMENTO",
                "Retome a tentativa aberta com a chave original.",
            )
        if attempt is None:
            number = op.store.attempt_count(order_id) + 1
            if number > 2:
                raise conflict(
                    "TRANSICAO_INVALIDA", "O limite de tentativas foi alcançado."
                )
            record = op.idempotency("order_payment", key, payload)
            attempt = PaymentRow(
                id=uuid4(),
                order_id=order_id,
                number=number,
                reference=uuid4(),
                status=AttemptStatus.PENDING,
                amount=order.total,
                started_at=now,
                reconcile_by=order.expires_at + self.grace,
                dispatches=0,
            )
            op.store.add(attempt)
            op.store.flush()
            record.order_id, record.attempt_id = order_id, attempt.id
        attempt.dispatches += 1
        self._event(op, attempt, order, "ENVIO")
        dispatch = Dispatch(
            order_id,
            attempt.id,
            attempt.reference,
            attempt.number,
            attempt.dispatches,
            attempt.amount,
            attempt.reconcile_by,
            self.scenarios.get(order.created_by),
        )
        op.store.commit()

        try:
            outcome = self.gateway.request(dispatch)
        except GatewayFailure as failure:
            return self._technical_failure(op, dispatch, failure)
        return self._finish(op, order_id, dispatch.attempt_id, outcome)

    def _technical_failure(self, op, dispatch, failure):
        order = require_resource(op.store.order(dispatch.order_id, lock=True))
        attempt = require_resource(op.store.attempt(dispatch.attempt_id))
        if attempt.status not in OPEN_ATTEMPTS:
            return op.store.payment_idempotency(attempt.id).response_body
        attempt.status = AttemptStatus.TECHNICAL_FAILURE
        self._event(
            op,
            attempt,
            order,
            "TIMEOUT" if failure.timeout else "INDISPONIVEL",
            audit=True,
        )
        op.store.commit()
        if failure.timeout:
            raise BusinessError(
                504,
                "TEMPO_LIMITE_GATEWAY",
                "Resultado incerto. Repita a chave original.",
            )
        raise BusinessError(
            503,
            "GATEWAY_INDISPONIVEL",
            "Gateway indisponível. Repita a chave original.",
        )

    def _finish(self, op, order_id, attempt_id, outcome):
        order = require_resource(op.store.order(order_id, lock=True))
        attempt = require_resource(op.store.attempt(attempt_id))
        record = op.store.payment_idempotency(attempt_id)
        if attempt.status not in OPEN_ATTEMPTS:
            return record.response_body
        if outcome not in (
            AttemptStatus.APPROVED,
            AttemptStatus.DECLINED,
            AttemptStatus.NOT_PROCESSED,
        ):
            raise RuntimeError("Decisão inválida no adaptador de pagamento")
        now = self.clock()
        attempt.status, attempt.decided_at = outcome, now
        decision = {
            AttemptStatus.APPROVED: "APROVADO",
            AttemptStatus.DECLINED: "RECUSADO",
            AttemptStatus.NOT_PROCESSED: "NAO_PROCESSADO",
        }[outcome]
        self._event(op, attempt, order, decision, audit=True)
        if outcome == AttemptStatus.APPROVED:
            close_reservations(
                op, order, sale=True, now=now, reason="PAGAMENTO_APROVADO"
            )
            record_transition(op, order, OrderStatus.PAID, "PAGAMENTO_APROVADO")
        elif outcome == AttemptStatus.NOT_PROCESSED:
            cancel_waiting(op, order, "REFERENCIA_ENCERRADA", now)
        elif attempt.number == 2 or now >= order.expires_at:
            reason = "SEGUNDA_RECUSA" if attempt.number == 2 else "RESERVA_EXPIRADA"
            cancel_waiting(op, order, reason, now)
        body = remember(
            record,
            {
                "id": str(attempt.id),
                "pedidoId": str(order.id),
                "numeroTentativa": attempt.number,
                "resultado": decision,
                "statusPedido": order.status,
                "podeTentarNovamente": order.status == OrderStatus.WAITING,
            },
        )
        op.store.commit()
        return body

    def reconcile_order(self, order_id):
        with self.sessions() as session:
            store = CommerceStore(session)
            op = Operation(store, uuid4())
            order = store.order(order_id, lock=True)
            now = self.clock()
            if (
                order is None
                or order.status != OrderStatus.WAITING
                or now < order.expires_at
            ):
                return
            attempt = store.open_attempt(order_id)
            if attempt is None:
                cancel_waiting(op, order, "RESERVA_EXPIRADA", now)
                store.commit()
                return
            attempt_id, reference, reconcile_by = (
                attempt.id,
                attempt.reference,
                attempt.reconcile_by,
            )
            store.commit()

            outcome = (
                self.gateway.resolve_or_close(reference)
                if self.clock() >= reconcile_by
                else self.gateway.lookup(reference)
            )
            if outcome is not None:
                self._finish(op, order_id, attempt_id, outcome)

    def reconcile_due(self):
        after = None
        cutoff = self.clock()
        while True:
            with self.sessions() as session:
                rows = CommerceStore(session).due_orders(cutoff, 100, after=after)
            if not rows:
                return
            for _, order_id in rows:
                self.reconcile_order(order_id)
            after = rows[-1]
