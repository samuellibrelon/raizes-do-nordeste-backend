from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt
import pytest
from pydantic import ValidationError

from raizes.application.errors import AuthenticationRequired
from raizes.config import Settings
from raizes.domain.identity import Principal, PrincipalKind, Role
from raizes.infrastructure.security import AccessTokens, ArgonPasswords

KEY = "segredo-ficticio-de-teste-usado-apenas-no-processo-0001"
DATABASE_URL = "postgresql+psycopg://usuario:ficticio@localhost:55432/raizes_test"


def settings(**values):
    return Settings(
        _env_file=None, **({"database_url": DATABASE_URL, "jwt_secret": KEY} | values)
    )


def test_reservation_and_reconciliation_are_configurable(monkeypatch):
    monkeypatch.setenv("STOCK_RESERVATION_MINUTES", "17")
    monkeypatch.setenv("PAYMENT_RECONCILIATION_GRACE_SECONDS", "95")
    assert settings().stock_reservation_minutes == 17
    assert settings().payment_reconciliation_grace_seconds == 95


@pytest.mark.parametrize(
    "values",
    [
        {"jwt_secret": "substitua-por-uma-chave-local"},
        {"database_url": "postgresql://localhost/raizes"},
        {"stock_reservation_minutes": 0},
        {"payment_reconciliation_grace_seconds": 0},
    ],
)
def test_invalid_configuration_is_rejected(values):
    with pytest.raises(ValidationError) as error:
        settings(**values)
    assert "input_value" not in str(error.value)


def test_password_hash_and_dummy_verification():
    passwords = ArgonPasswords()
    first = passwords.hash("senha-local-ficticia")
    second = passwords.hash("senha-local-ficticia")
    assert first.startswith("$argon2id$") and first != second
    assert passwords.verify("senha-local-ficticia", first)
    assert not passwords.verify("senha-incorreta", first)
    assert not passwords.verify("senha-sintetica-para-verificacao-uniforme", None)


def test_token_round_trip_and_wrong_signature():
    service = AccessTokens(KEY, 30)
    principal_id = uuid4()
    token = service.issue(principal_id)
    assert service.subject(token) == principal_id
    assert set(jwt.decode(token, options={"verify_signature": False})) == {
        "iss",
        "aud",
        "exp",
        "iat",
        "sub",
    }
    with pytest.raises(AuthenticationRequired):
        AccessTokens(KEY + "-outro", 30).subject(token)


@pytest.mark.parametrize(
    "override",
    [
        {"aud": "outro-sistema"},
        {"iss": "outro-emissor"},
        {"exp": datetime.now(UTC) - timedelta(seconds=5)},
        {"sub": "nao-e-uuid"},
    ],
)
def test_invalid_claims_deny_access(override):
    now = datetime.now(UTC)
    claims = {
        "sub": str(uuid4()),
        "iss": "raizes-do-nordeste",
        "aud": "raizes-api",
        "iat": now - timedelta(minutes=1),
        "exp": now + timedelta(minutes=1),
    }
    token = jwt.encode(claims | override, KEY, algorithm="HS256")
    with pytest.raises(AuthenticationRequired):
        AccessTokens(KEY, 30).subject(token)


def test_scope_for_manager_admin_customer_and_device():
    unit, other = uuid4(), uuid4()
    assets = (
        (PrincipalKind.HUMAN, Role.MANAGER, unit, True, False),
        (PrincipalKind.HUMAN, Role.ADMIN, None, True, True),
        (PrincipalKind.HUMAN, Role.CUSTOMER, None, False, False),
        (PrincipalKind.DEVICE, None, unit, True, False),
    )
    for kind, role, home, own, foreign in assets:
        principal = Principal(
            uuid4(), kind, role, home, "ficticio@example.com", "hash-ficticio"
        )
        assert principal.can_access_unit(unit) == own
        assert principal.can_access_unit(other) == foreign
        assert "hash-ficticio" not in repr(principal)
