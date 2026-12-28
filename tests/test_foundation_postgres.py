import json
import logging
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import func, inspect, select, text, update
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError

from raizes.api.main import create_app
from raizes.domain.identity import PrincipalKind, Role
from raizes.infrastructure.database import build_engine
from raizes.infrastructure.models import PrincipalRow, UnitRow
from raizes.infrastructure.seed import seed_demo

PASSWORD = "Senha-de-teste-da-fundacao-42!"


@pytest.fixture(scope="module")
def migrated(database):
    engine, _, _ = database
    config = Config("alembic.ini")
    with engine.connect() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
        command.check(config)
    seed_demo(engine, PASSWORD)
    return database


@pytest.fixture
def client(migrated):
    engine, settings, _ = migrated
    with TestClient(create_app(settings, engine=engine)) as client:
        yield client


def _login(client, email="cliente@example.com", password=PASSWORD):
    return client.post("/api/v1/auth/login", json={"email": email, "senha": password})


def _header(response):
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['accessToken']}"}


def test_migration_and_seed_preserve_constraints(migrated):
    engine, _, schema = migrated
    assert {
        "alembic_version",
        "principals",
        "units",
    } <= set(inspect(engine).get_table_names(schema=schema))
    seed_demo(engine, PASSWORD)
    with engine.connect() as connection:
        assert (
            connection.scalar(text("select version_num from alembic_version"))
            == ScriptDirectory.from_config(Config("alembic.ini")).get_current_head()
        )
        assert connection.scalar(select(func.count()).select_from(UnitRow)) == 2
        assert connection.scalar(select(func.count()).select_from(PrincipalRow)) == 7
    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(
            PrincipalRow.__table__.insert().values(
                id=uuid4(),
                kind=PrincipalKind.HUMAN,
                role=Role.MANAGER,
                unit_id=None,
                login="invalido@example.com",
                password_hash="ficticio",
            )
        )


def test_signup_hashes_password_and_reports_conflict(client, migrated):
    engine, _, _ = migrated
    email = f"cadastro-{uuid4().hex}@example.com"
    payload = {"email": email, "senha": PASSWORD}
    created = client.post("/api/v1/usuarios", json=payload)
    assert created.status_code == 201, created.text
    assert set(created.json()) == {"id", "perfil"}
    assert created.json()["perfil"] == "CLIENTE"
    with engine.connect() as connection:
        stored_hash = connection.scalar(
            select(PrincipalRow.password_hash).where(PrincipalRow.login == email)
        )
    assert stored_hash.startswith("$argon2id$") and PASSWORD not in stored_hash
    duplicate = client.post("/api/v1/usuarios", json=payload)
    assert (
        duplicate.status_code == 409
        and duplicate.json()["error"] == "CONTA_INDISPONIVEL"
    )


def test_signup_denies_client_supplied_role_and_redacts_validation(client):
    response = client.post(
        "/api/v1/usuarios",
        json={
            "email": "invalido",
            "senha": "senha-oculta",
            "perfil": "ADMIN_MATRIZ",
        },
    )
    assert response.status_code == 422 and response.json()["error"] == "CAMPO_INVALIDO"
    assert "invalido" not in response.text and "oculta" not in response.text
    assert "perfil" not in response.text


def test_login_and_current_human_profile(client):
    token = _login(client, "ATENDENTE@example.com")
    assert token.headers["cache-control"] == "no-store"
    assert set(token.json()) == {"accessToken", "tokenType", "expiresIn"}
    assert token.json()["tokenType"] == "Bearer"
    response = client.get("/api/v1/usuarios/me", headers=_header(token))
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    assert response.json()["perfil"] == "ATENDENTE" and response.json()["unidadeId"]


def test_bad_login_is_uniform(client):
    wrong = _login(client, password="senha-incorreta")
    nonexistent = _login(client, "nao-existe@example.com", "senha-incorreta")
    assert wrong.status_code == nonexistent.status_code == 401
    assert (
        wrong.json()["error"] == nonexistent.json()["error"] == "CREDENCIAIS_INVALIDAS"
    )
    assert wrong.json()["message"] == nonexistent.json()["message"]


@pytest.mark.parametrize("authorization", [None, "Bearer token-invalido"])
def test_protected_route_requires_valid_token(client, authorization):
    headers = {"Authorization": authorization} if authorization else {}
    response = client.get("/api/v1/usuarios/me", headers=headers)
    assert (
        response.status_code == 401 and response.headers["www-authenticate"] == "Bearer"
    )
    assert response.json()["error"] == "NAO_AUTENTICADO"
    assert response.headers["x-request-id"] == response.json()["requestId"]
    assert response.headers["cache-control"] == "no-store"


def test_totem_has_no_access_to_human_profile(client):
    response = client.get(
        "/api/v1/usuarios/me", headers=_header(_login(client, "totem@example.com"))
    )
    assert response.status_code == 403 and response.json()["error"] == "SEM_PERMISSAO"


def test_live_token_obeys_disabled_account(client, migrated):
    engine, _, _ = migrated
    login = f"inativacao-{uuid4().hex}@example.com"
    assert (
        client.post(
            "/api/v1/usuarios", json={"email": login, "senha": PASSWORD}
        ).status_code
        == 201
    )
    header = _header(_login(client, login))
    with engine.begin() as connection:
        connection.execute(
            update(PrincipalRow).where(PrincipalRow.login == login).values(active=False)
        )
    response = client.get("/api/v1/usuarios/me", headers=header)
    assert response.status_code == 401


def test_openapi_and_health(client):
    assert client.get("/health/live").json() == {"status": "ok"}
    assert client.get("/health/ready").json() == {"status": "ok"}
    assert client.get("/docs").status_code == 200
    document = client.get("/openapi.json").json()
    assert document["paths"]["/api/v1/usuarios/me"]["get"]["security"] == [
        {"HTTPBearer": []}
    ]
    validation = document["paths"]["/api/v1/usuarios"]["post"]["responses"]["422"]
    assert validation["content"]["application/json"]["schema"]["$ref"].endswith(
        "/ErrorResponse"
    )


def test_openapi_documents_json_examples_and_matches_export(client):
    document = client.get("/openapi.json").json()
    export = Path(__file__).resolve().parents[1] / "docs" / "openapi.json"
    assert document == json.loads(export.read_text(encoding="utf-8"))

    for path, methods in document["paths"].items():
        for method, operation in methods.items():
            context = f"{method.upper()} {path}"
            if "requestBody" in operation:
                body = operation["requestBody"]["content"]["application/json"]
                assert isinstance(body.get("example"), dict), context
            for status, response in operation["responses"].items():
                if status.startswith("2") and "application/json" in response.get(
                    "content", {}
                ):
                    content = response["content"]["application/json"]
                    assert isinstance(content.get("example"), dict), (
                        f"{context} {status}"
                    )


def test_readiness_fails_on_disconnected_database(migrated):
    _, settings, _ = migrated
    url = make_url(settings.database_url.get_secret_value()).set(
        host="127.0.0.1", port=1
    )
    unavailable = build_engine(SecretStr(url.render_as_string(hide_password=False)))
    try:
        with TestClient(create_app(settings, engine=unavailable)) as client:
            assert client.get("/health/live").status_code == 200
            response = client.get("/health/ready")
            assert (
                response.status_code == 503
                and response.json()["error"] == "BANCO_INDISPONIVEL"
            )
            assert "127.0.0.1" not in response.text
    finally:
        unavailable.dispose()


def test_logging_excludes_credentials_and_query_string(client, caplog):
    logger = logging.getLogger("raizes.http")
    logger.addHandler(caplog.handler)
    try:
        response = client.post(
            "/api/v1/auth/login?token=valor-privado",
            json={
                "email": "cliente@example.com",
                "senha": "senha-de-log-privada",
            },
        )
    finally:
        logger.removeHandler(caplog.handler)
    assert response.status_code == 401
    event = next(item for item in caplog.records if item.name == "raizes.http")
    serialized = json.dumps(event.__dict__, default=str)
    assert event.fields["requestId"] == response.headers["x-request-id"]
    assert "cliente@example.com" not in serialized
    assert (
        "valor-privado" not in serialized and "senha-de-log-privada" not in serialized
    )
