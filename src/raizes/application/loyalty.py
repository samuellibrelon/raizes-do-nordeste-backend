"""Consentimento versionado e lançamentos de pontos."""

from raizes.application.errors import BusinessError, PermissionDenied, conflict
from raizes.application.operations import remember, require_resource
from raizes.domain.commerce import OrderStatus
from raizes.domain.identity import Role
from raizes.domain.loyalty import BENEFIT, NOTICE, PURPOSE, ConsentState, Decision
from raizes.infrastructure.loyalty_models import ConsentRow, LoyaltyEntryRow
from raizes.infrastructure.loyalty_store import LoyaltyStore


def _state(policy, latest):
    return (
        policy.consent_state(latest.notice_version, latest.decision)
        if latest
        else ConsentState.MISSING
    )


def _customer_scope(op, *, read=False):
    store = LoyaltyStore(op.store.session)
    customer = require_resource(store.lock_customer(op.actor.id, read=read))
    if not customer.active or customer.role != Role.CUSTOMER:
        raise PermissionDenied
    return store


def consent_view(row):
    return {
        "id": str(row.id),
        "finalidade": row.purpose,
        "versaoAviso": row.notice_version,
        "decisao": row.decision,
        "ocorreuEm": row.occurred_at.isoformat(),
    }


def consent_current(op, policy):
    store = _customer_scope(op, read=True)
    latest = store.latest(op.actor.id)
    body = {
        "finalidade": PURPOSE,
        "estado": _state(policy, latest),
        "versaoVigente": policy.notice_version,
        "aviso": NOTICE,
        "ultimoEvento": consent_view(latest) if latest else None,
    }
    op.audit("CONSULTAR_CONSENTIMENTO", "CONSENTIMENTO", op.actor.id)
    op.store.commit()
    return body


def consent_history(op, page, limit):
    store = _customer_scope(op, read=True)
    rows, total = store.consents(op.actor.id, page, limit)
    items = [consent_view(row) for row in rows]
    op.audit("CONSULTAR_CONSENTIMENTO", "CONSENTIMENTO", op.actor.id)
    op.store.commit()
    return items, total


def change_consent(op, policy, decision, supplied_version):
    store = _customer_scope(op)
    latest = store.latest(op.actor.id)
    if decision == Decision.GRANT:
        if (
            supplied_version != policy.notice_version
            or _state(policy, latest) == ConsentState.ACTIVE
        ):
            raise conflict(
                "CONSENTIMENTO_EM_CONFLITO",
                "Confirme a versão vigente. A autorização pode já estar ativa.",
            )
        version = policy.notice_version
    else:
        if latest is None or latest.decision != Decision.GRANT:
            raise conflict(
                "CONSENTIMENTO_EM_CONFLITO",
                "Não há autorização concedida para revogar.",
            )
        version = latest.notice_version
    event = ConsentRow(
        customer_id=op.actor.id,
        purpose=PURPOSE,
        decision=decision,
        notice_version=version,
    )
    op.store.add(event)
    op.store.flush()
    body = consent_view(event)
    op.audit("REGISTRAR_CONSENTIMENTO", "CONSENTIMENTO", event.id, result=decision)
    op.store.commit()
    return body


def credit_for_delivery(op, order, policy):
    if order.status != OrderStatus.DELIVERED or order.customer_id is None:
        return
    store = LoyaltyStore(op.store.session)
    customer = require_resource(store.lock_customer(order.customer_id))
    latest = store.latest(customer.id)
    points = policy.credit(order.total)
    if (
        not customer.active
        or customer.role != Role.CUSTOMER
        or not points
        or _state(policy, latest) != ConsentState.ACTIVE
    ):
        return
    if store.credit_once(customer.id, order.id, latest.id, points) is not None:
        op.audit("CREDITAR_PONTOS", "PEDIDO", order.id, order.unit_id)


def balance(op, policy):
    store = _customer_scope(op, read=True)
    latest = store.latest(op.actor.id)
    body = {
        "saldo": store.balance(op.actor.id),
        "participante": _state(policy, latest) == ConsentState.ACTIVE,
        "custoResgate": policy.redemption_cost,
        "beneficio": BENEFIT,
    }
    op.audit("CONSULTAR_SALDO_PONTOS", "FIDELIZACAO", op.actor.id)
    op.store.commit()
    return body


def entry_view(entry):
    return {
        "id": str(entry.id),
        "tipo": entry.kind,
        "pontos": entry.points,
        "pedidoId": str(entry.order_id) if entry.order_id else None,
        "beneficio": entry.benefit,
        "ocorreuEm": entry.occurred_at.isoformat(),
    }


def ledger(op, page, limit):
    store = _customer_scope(op, read=True)
    rows, total = store.ledger(op.actor.id, page, limit)
    items = [entry_view(entry) for entry in rows]
    op.audit("CONSULTAR_HISTORICO_PONTOS", "FIDELIZACAO", op.actor.id)
    op.store.commit()
    return items, total


def redeem(op, policy, key, benefit):
    store = _customer_scope(op)
    consent = store.latest(op.actor.id)
    if _state(policy, consent) != ConsentState.ACTIVE:
        raise BusinessError(
            403,
            "CONSENTIMENTO_NECESSARIO",
            "Autorize a fidelização na versão vigente para resgatar.",
        )
    record = op.idempotency("loyalty_redeem", key, [benefit])
    if record.response_body is not None:
        return record.response_body
    current = store.balance(op.actor.id)
    if current < policy.redemption_cost:
        raise conflict(
            "PONTOS_INSUFICIENTES", "O saldo não cobre o benefício solicitado."
        )
    entry = LoyaltyEntryRow(
        customer_id=op.actor.id,
        consent_id=consent.id,
        kind="RESGATE",
        points=-policy.redemption_cost,
        benefit=benefit,
    )
    op.store.add(entry)
    op.store.flush()
    body = remember(
        record,
        entry_view(entry) | {"saldoAposResgate": current - policy.redemption_cost},
    )
    op.audit("RESGATAR_PONTOS", "FIDELIZACAO", entry.id)
    op.store.commit()
    return body
