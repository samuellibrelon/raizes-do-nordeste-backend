"""Cadastro, login e recuperação da identidade vigente."""

from typing import Protocol
from uuid import UUID, uuid4

from raizes.application.errors import AuthenticationRequired, InvalidCredentials
from raizes.domain.identity import Principal, PrincipalKind, Role


class PrincipalStore(Protocol):
    def by_id(self, principal_id: UUID) -> Principal | None: ...
    def by_login(self, login: str) -> Principal | None: ...
    def add(self, principal: Principal) -> None: ...


class PasswordService(Protocol):
    def hash(self, password: str) -> str: ...
    def verify(self, password: str, password_hash: str | None) -> bool: ...


def register_customer(
    store: PrincipalStore, passwords: PasswordService, login: str, password: str
) -> Principal:
    principal = Principal(
        id=uuid4(),
        kind=PrincipalKind.HUMAN,
        role=Role.CUSTOMER,
        unit_id=None,
        login=login.casefold(),
        password_hash=passwords.hash(password),
    )
    store.add(principal)
    return principal


def authenticate(
    store: PrincipalStore, passwords: PasswordService, login: str, password: str
) -> Principal:
    principal = store.by_login(login.casefold())
    valid = passwords.verify(password, principal.password_hash if principal else None)
    if not valid or principal is None or not principal.active:
        raise InvalidCredentials
    return principal


def resolve_principal(store: PrincipalStore, principal_id: UUID) -> Principal:
    principal = store.by_id(principal_id)
    if principal is None or not principal.active:
        raise AuthenticationRequired
    return principal
