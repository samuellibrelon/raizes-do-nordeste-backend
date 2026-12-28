"""Repositório de identidades em PostgreSQL."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from raizes.application.errors import AccountUnavailable
from raizes.domain.identity import Principal
from raizes.infrastructure.models import PrincipalRow


def _principal(row: PrincipalRow | None) -> Principal | None:
    if row is None:
        return None
    return Principal(
        id=row.id,
        kind=row.kind,
        role=row.role,
        unit_id=row.unit_id,
        login=row.login,
        password_hash=row.password_hash,
        active=row.active,
    )


class SqlPrincipalStore:
    def __init__(self, session: Session) -> None:
        self._session = session

    def by_id(self, principal_id: UUID) -> Principal | None:
        return _principal(self._session.get(PrincipalRow, principal_id))

    def by_login(self, login: str) -> Principal | None:
        return _principal(
            self._session.scalar(
                select(PrincipalRow).where(PrincipalRow.login == login)
            )
        )

    def add(self, principal: Principal) -> None:
        self._session.add(
            PrincipalRow(
                id=principal.id,
                kind=principal.kind,
                role=principal.role,
                unit_id=principal.unit_id,
                login=principal.login,
                password_hash=principal.password_hash,
                active=principal.active,
            )
        )
        try:
            self._session.commit()
        except IntegrityError as exc:
            self._session.rollback()
            if (
                getattr(getattr(exc.orig, "diag", None), "constraint_name", None)
                == "uq_principals_login"
            ):
                raise AccountUnavailable from exc
            raise
