from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from threading import Barrier
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from test_commerce_postgres import (
    CARUARU,
    CUSCUZ,
    RECIFE,
    command_headers,
    order,
    pay,
    status,
)

from raizes.api.main import create_app
from raizes.application.loyalty import credit_for_delivery
from raizes.application.operations import Operation
from raizes.domain.demo import demo_id
from raizes.infrastructure.commerce_models import (
    HistoryRow,
    ItemRow,
    OrderRow,
    PaymentEventRow,
    PaymentRow,
)
from raizes.infrastructure.commerce_store import CommerceStore
from raizes.infrastructure.loyalty_models import LoyaltyEntryRow
from raizes.infrastructure.seed import seed_demo
from raizes.infrastructure.seed_commerce import seed_commerce

PASSWORD = "Senha-testes-complementos-42!"
CONSENTS = "/api/v1/usuarios/me/consentimentos"
CURRENT = f"{CONSENTS}/atual"
BALANCE = "/api/v1/fidelidade/saldo"
REDEEM = "/api/v1/fidelidade/resgates"
LEDGER = "/api/v1/fidelidade/movimentacoes"
OPERATION = "/api/v1/indicadores/operacao"
STOCK = "/api/v1/indicadores/estoque"
START = datetime(2026, 4, 10, tzinfo=UTC)
END = START + timedelta(days=1)


@pytest.fixture(scope="module")
def complement_db(database):
    engine, settings, _ = database
    config = Config("alembic.ini")
    with engine.connect() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
        command.check(config)
    seed_demo(engine, PASSWORD)
    seed_commerce(engine, PASSWORD)
    return engine, settings


@pytest.fixture
def app(complement_db):
    engine, settings = complement_db
    return create_app(settings, engine=engine, start_reconciler=False)


@pytest.fixture
def client(app):
    with TestClient(app) as http:
        yield http


def login(client, name):
    response = client.post(
        "/api/v1/auth/login", json={"email": f"{name}@example.com", "senha": PASSWORD}
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['accessToken']}"}


def new_customer(client):
    email = f"{uuid4().hex}@example.com"
    body = {"email": email, "senha": PASSWORD}
    assert client.post("/api/v1/usuarios", json=body).status_code == 201
    login_response = client.post("/api/v1/auth/login", json=body)
    return {"Authorization": f"Bearer {login_response.json()['accessToken']}"}


def change_consent(client, token, decision="CONCEDER", version="2026-01"):
    return client.post(
        CONSENTS,
        headers=token,
        json={"finalidade": "FIDELIZACAO", "versaoAviso": version, "decisao": decision},
    )


def redeem(client, token, key=None):
    return client.post(
        REDEEM,
        headers=command_headers(token, key),
        json={"beneficio": "BENEFICIO_DEMONSTRATIVO"},
    )


def ready_order(client, customer):
    created = order(client, customer)
    assert created.status_code == 201, created.text
    order_id = created.json()["id"]
    assert pay(client, customer, order_id).status_code == 201
    kitchen = login(client, "cozinha")
    assert status(client, kitchen, order_id, "EM_PREPARO").status_code == 200
    assert status(client, kitchen, order_id, "PRONTO").status_code == 200
    return order_id


def deliver(client, order_id):
    result = status(client, login(client, "atendente"), order_id, "ENTREGUE")
    assert result.status_code == 200, result.text


def test_consent_history_revocation_and_audit(client):
    token = new_customer(client)
    assert client.get(CURRENT, headers=token).json()["estado"] == "SEM_REGISTRO"
    assert redeem(client, token).json()["error"] == "CONSENTIMENTO_NECESSARIO"
    assert change_consent(client, token, version="obsoleta").status_code == 409
    granted = change_consent(client, token)
    assert granted.status_code == 201, granted.text
    assert granted.json()["versaoAviso"] == "2026-01" and granted.json()["ocorreuEm"]
    assert client.get(CURRENT, headers=token).json()["estado"] == "ATIVO"
    assert change_consent(client, token).status_code == 409
    assert redeem(client, token).json()["error"] == "PONTOS_INSUFICIENTES"
    revoked = change_consent(client, token, "REVOGAR", None)
    assert revoked.status_code == 201 and revoked.json()["versaoAviso"] == "2026-01"
    assert client.get(CURRENT, headers=token).json()["estado"] == "REVOGADO"
    events = client.get(CONSENTS, headers=token, params={"limit": 1}).json()
    assert events["total"] == 2 and events["items"][0]["decisao"] == "REVOGAR"
    assert client.get(CONSENTS, headers=new_customer(client)).json()["total"] == 0
    assert client.get(CONSENTS, headers=login(client, "gerente")).status_code == 403
    assert redeem(client, token).status_code == 403
    assert client.get(BALANCE, headers=token).json()["saldo"] == 0
    audit = client.get(
        "/api/v1/auditorias",
        headers=login(client, "matriz"),
        params={"recursoId": revoked.json()["id"]},
    )
    assert audit.status_code == 200
    assert {(e["acao"], e["resultado"]) for e in audit.json()["items"]} == {
        ("REGISTRAR_CONSENTIMENTO", "REVOGAR")
    }
    assert "@example.com" not in audit.text and "2026-01" not in audit.text


def test_delivered_order_credit_and_idempotent_redeem(client, app, complement_db):
    engine, _ = complement_db
    token = new_customer(client)
    assert change_consent(client, token).status_code == 201
    oid = ready_order(client, token)
    assert client.get(BALANCE, headers=token).json()["saldo"] == 0
    deliver(client, oid)
    assert client.get(BALANCE, headers=token).json()["saldo"] == 12
    # Reexecuta o caso de uso contra o banco para provar a trava única além do guard de status HTTP.
    with Session(engine) as session, session.begin():
        operation = Operation(CommerceStore(session), uuid4())
        credit_for_delivery(
            operation, session.get(OrderRow, UUID(oid)), app.state.loyalty_policy
        )
    assert (
        status(client, login(client, "atendente"), oid, "ENTREGUE").status_code == 409
    )
    key = str(uuid4())
    first = redeem(client, token, key)
    assert first.status_code == 201, first.text
    assert first.json()["pontos"] == -10 and first.json()["saldoAposResgate"] == 2
    assert redeem(client, token, key).json() == first.json()
    assert client.get(BALANCE, headers=token).json()["saldo"] == 2
    rows = client.get(LEDGER, headers=token).json()["items"]
    assert [(r["tipo"], r["pontos"], r["pedidoId"]) for r in rows] == [
        ("RESGATE", -10, None),
        ("CREDITO", 12, oid),
    ]


def test_revoked_or_anonymous_delivery_creates_no_credit(client, complement_db):
    engine, _ = complement_db
    token = new_customer(client)
    assert change_consent(client, token).status_code == 201
    cancelled = order(client, token).json()["id"]
    assert (
        client.post(
            f"/api/v1/pedidos/{cancelled}/cancelamentos",
            headers=token,
            json={"motivo": "DESISTENCIA"},
        ).status_code
        == 201
    )
    oid = ready_order(client, token)
    assert change_consent(client, token, "REVOGAR").status_code == 201
    deliver(client, oid)
    assert client.get(LEDGER, headers=token).json()["total"] == 0
    assert change_consent(client, token).status_code == 201
    assert client.get(BALANCE, headers=token).json()["saldo"] == 0
    attendant, kitchen = login(client, "atendente"), login(client, "cozinha")
    anonymous = order(client, attendant, channel="BALCAO").json()["id"]
    assert pay(client, attendant, anonymous).status_code == 201
    assert status(client, kitchen, anonymous, "EM_PREPARO").status_code == 200
    assert status(client, kitchen, anonymous, "PRONTO").status_code == 200
    deliver(client, anonymous)
    with engine.connect() as connection:
        assert (
            connection.scalar(
                select(func.count())
                .select_from(LoyaltyEntryRow)
                .where(
                    LoyaltyEntryRow.order_id.in_(
                        [UUID(oid), UUID(cancelled), UUID(anonymous)]
                    ),
                )
            )
            == 0
        )


def test_concurrent_redemptions_cannot_overdraw(client):
    token = new_customer(client)
    assert change_consent(client, token).status_code == 201
    deliver(client, ready_order(client, token))
    barrier = Barrier(2)

    def request_redemption():
        barrier.wait(timeout=5)
        return redeem(client, token)

    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = [
            future.result(timeout=10)
            for future in [
                pool.submit(request_redemption),
                pool.submit(request_redemption),
            ]
        ]
    assert sorted(r.status_code for r in responses) == [201, 409], [
        r.text for r in responses
    ]
    assert client.get(BALANCE, headers=token).json()["saldo"] == 2


def test_notice_version_change_blocks_new_use_until_fresh_consent(client, app):
    from raizes.domain.loyalty import LoyaltyPolicy

    token = new_customer(client)
    assert change_consent(client, token).status_code == 201
    oid = ready_order(client, token)
    app.state.loyalty_policy = LoyaltyPolicy("2026-02", 1, 10)
    assert client.get(CURRENT, headers=token).json()["estado"] == "DESATUALIZADO"
    assert redeem(client, token).status_code == 403
    deliver(client, oid)
    assert client.get(BALANCE, headers=token).json()["saldo"] == 0
    assert change_consent(client, token, version="2026-02").status_code == 201
    assert client.get(CURRENT, headers=token).json()["estado"] == "ATIVO"


@pytest.fixture(scope="module")
def metric_rows(complement_db):
    engine, _ = complement_db
    customer = demo_id("principal", "cliente")

    def add_order(
        session, unit, product, total, created_at, channel, state, delivered_at=None
    ):
        oid = uuid4()
        session.add(
            OrderRow(
                id=oid,
                unit_id=UUID(unit),
                created_by=customer,
                customer_id=customer,
                channel=channel,
                status=state,
                total=Decimal(total),
                created_at=created_at,
                expires_at=created_at + timedelta(minutes=10),
            )
        )
        session.flush()
        session.add(
            ItemRow(
                order_id=oid,
                unit_id=UUID(unit),
                product_id=UUID(product),
                quantity=1,
                unit_price=Decimal(total),
            )
        )
        if delivered_at is not None:
            session.add(
                HistoryRow(
                    order_id=oid,
                    from_status="PRONTO",
                    to_status="ENTREGUE",
                    reason="OPERACAO_UNIDADE",
                    occurred_at=delivered_at,
                )
            )
        return oid

    def attempt(session, oid, number, date, outcome):
        aid = uuid4()
        session.add(
            PaymentRow(
                id=aid,
                order_id=oid,
                number=number,
                reference=uuid4(),
                status=outcome,
                amount=Decimal("20.00"),
                started_at=date,
                decided_at=date + timedelta(seconds=1),
                reconcile_by=date + timedelta(minutes=12),
                dispatches=1,
            )
        )
        session.flush()
        return aid

    with Session(engine) as session, session.begin():
        ids = []
        for index, elapsed in enumerate((30, 60, 90, 120, 150)):
            created = START + timedelta(seconds=(-30 if index == 0 else index * 60))
            ids.append(
                add_order(
                    session,
                    RECIFE,
                    CUSCUZ,
                    20 + index * 10,
                    created,
                    "APP",
                    "ENTREGUE",
                    created + timedelta(seconds=elapsed),
                )
            )
        add_order(session, RECIFE, CUSCUZ, 13, START, "WEB", "CANCELADO")
        add_order(session, RECIFE, CUSCUZ, 18, END, "WEB", "AGUARDANDO_PAGAMENTO")
        add_order(
            session,
            CARUARU,
            str(demo_id("produto", "BOLO-JUNINO")),
            30,
            START,
            "WEB",
            "ENTREGUE",
            START + timedelta(seconds=60),
        )
        first = attempt(session, ids[0], 1, START - timedelta(seconds=10), "DECLINED")
        attempt(session, ids[1], 1, START + timedelta(seconds=65), "DECLINED")
        second = attempt(session, ids[1], 2, START + timedelta(seconds=90), "APPROVED")
        for aid, kind, stamp in [
            (first, "TIMEOUT", START),
            (second, "INDISPONIVEL", START + timedelta(seconds=92)),
            (second, "TIMEOUT", END),
        ]:
            session.add(
                PaymentEventRow(
                    attempt_id=aid, kind=kind, request_id=uuid4(), occurred_at=stamp
                )
            )
    return ids


def filters(**extra):
    return {"inicio": START.isoformat(), "fim": END.isoformat()} | extra


def test_metrics_respect_grain_window_and_empty_denominators(client, metric_rows):
    manager = login(client, "gerente")
    response = client.get(OPERATION, headers=manager, params=filters())
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["escopo"] == "UNIDADE" and data["unidadeId"] == RECIFE
    assert data["pedidos"] == 5 and data["vendasConcluidas"] == 5
    assert data["valorVendasConcluidas"] == "200.00" and data["ticketMedio"] == "40.00"
    assert data["porStatus"]["ENTREGUE"] == 4 and data["taxaCancelamentoPct"] == "20.00"
    assert (
        data["amostraTempoProcessamento"] == 5
        and data["tempoMedioProcessamentoSegundos"] == "90.00"
    )
    assert data["produtosMaisVendidos"][0]["quantidade"] == 5
    app = next(item for item in data["porCanal"] if item["canalPedido"] == "APP")
    assert (
        app["pedidos"] == 4
        and app["participacaoPct"] == "80.00"
        and app["vendasConcluidas"] == 5
    )
    payments = data["pagamentos"]
    assert (
        payments["tentativas"],
        payments["aprovadas"],
        payments["recusadas"],
        payments["taxaRecusaPct"],
    ) == (2, 1, 1, "50.00")
    assert payments["eventosTimeout"] == payments["eventosIndisponibilidade"] == 1
    web = client.get(
        OPERATION, headers=manager, params=filters(canalPedido="WEB")
    ).json()
    assert (
        web["pedidos"] == 1
        and web["vendasConcluidas"] == 0
        and web["ticketMedio"] is None
    )
    assert (
        web["tempoMedioProcessamentoSegundos"] is None
        and web["pagamentos"]["taxaRecusaPct"] is None
    )
    empty = client.get(
        OPERATION, headers=manager, params=filters(canalPedido="TOTEM")
    ).json()
    assert empty["pedidos"] == 0 and empty["taxaCancelamentoPct"] is None


def test_metric_scope_and_range_errors_are_enforced(client, metric_rows):
    manager = login(client, "gerente")
    admin = login(client, "matriz")
    user = login(client, "cliente")
    network = client.get(OPERATION, headers=admin, params=filters(escopo="REDE"))
    assert (
        network.status_code == 200
        and network.json()["valorVendasConcluidas"] == "230.00"
    ), network.text
    assert network.json()["pedidos"] == network.json()["vendasConcluidas"] == 6
    caruaru = client.get(
        OPERATION, headers=admin, params=filters(unidadeId=CARUARU)
    ).json()
    assert (
        caruaru["vendasConcluidas"] == 1
        and caruaru["tempoMedioProcessamentoSegundos"] is None
    )
    assert (
        client.get(
            OPERATION, headers=manager, params=filters(escopo="REDE")
        ).status_code
        == 403
    )
    assert (
        client.get(
            OPERATION, headers=manager, params=filters(unidadeId=CARUARU)
        ).status_code
        == 404
    )
    assert client.get(OPERATION, headers=user, params=filters()).status_code == 403
    assert (
        client.get(
            OPERATION, headers=admin, params=filters(fim=START.isoformat())
        ).json()["error"]
        == "PERIODO_INVALIDO"
    )
    assert (
        client.get(
            OPERATION, headers=admin, params=filters(escopo="REDE", unidadeId=RECIFE)
        ).status_code
        == 422
    )
    assert (
        client.get(
            OPERATION, headers=admin, params=filters(inicio="2026-04-10T00:00:00")
        ).status_code
        == 422
    )


def test_stock_snapshot_classification_and_limits(client):
    manager, admin = login(client, "gerente"), login(client, "matriz")
    all_stock = client.get(
        STOCK, headers=manager, params={"limiar": 100000, "limit": 1}
    )
    assert all_stock.status_code == 200, all_stock.text
    data = all_stock.json()
    assert data["total"] == data["ofertas"] and len(data["items"]) == 1
    assert data["ofertasCriticas"] >= 2 and data["ofertasIndisponiveis"] >= 1
    assert data["saldoFisico"] - data["reservado"] == data["disponivel"]
    missing = client.get(
        STOCK, headers=manager, params={"situacao": "INDISPONIVEL"}
    ).json()
    assert all(
        row["situacao"] == "INDISPONIVEL" and row["unidadeId"] == RECIFE
        for row in missing["items"]
    )
    assert missing["total"] == missing["ofertasIndisponiveis"]
    assert (
        client.get(STOCK, headers=manager, params={"escopo": "REDE"}).status_code == 403
    )
    net = client.get(STOCK, headers=admin).json()
    assert net["ofertas"] > data["ofertas"]
