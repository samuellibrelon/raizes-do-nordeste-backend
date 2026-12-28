"""Contexto de comandos, auditoria e idempotência."""

import hashlib
import json
from dataclasses import dataclass
from uuid import UUID

from raizes.application.errors import not_found
from raizes.domain.identity import Principal
from raizes.infrastructure.commerce_models import AuditRow
from raizes.infrastructure.commerce_store import CommerceStore


@dataclass(slots=True)
class Operation:
    store: CommerceStore
    request_id: UUID
    actor: Principal | None = None

    def audit(
        self, action, resource_type, resource_id=None, unit_id=None, *, result="SUCESSO"
    ):
        self.store.add(
            AuditRow(
                actor_id=self.actor.id if self.actor else None,
                unit_id=unit_id,
                resource_type=resource_type,
                resource_id=resource_id,
                action=action,
                result=result,
                request_id=self.request_id,
            )
        )

    def require_unit_scope(self, unit_id):
        if not self.actor.can_access_unit(unit_id):
            raise not_found()

    def idempotency(self, name, key, payload, *, create=True):
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        return self.store.idempotency(
            self.actor.id,
            name,
            key,
            hashlib.sha256(canonical.encode()).hexdigest(),
            create=create,
        )


def require_resource(row):
    if row is None:
        raise not_found()
    return row


def remember(record, body, status=201):
    record.response_status = status
    record.response_body = body
    return body
