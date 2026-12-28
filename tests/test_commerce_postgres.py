from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from threading import Barrier, Event
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import func, select, update

from raizes.api.main import create_app
from raizes.application.payments import Dispatch
from raizes.domain.commerce import AttemptStatus
from raizes.domain.demo import demo_id
from raizes.infrastructure.commerce_models import MovementRow, PaymentRow, StockRow
from raizes.infrastructure.mock_gateway import PostgresMockGateway
from raizes.infrastructure.seed import seed_demo
from raizes.infrastructure.seed_commerce import seed_commerce

PASSWORD = "Senha-de-teste-do-nucleo-42!"

RECIFE = str(demo_id("unidade", "recife"))
CARUARU = str(demo_id("unidade", "caruaru"))
CUSCUZ = str(demo_id("produto", "CUSCUZ"))
TAPIOCA = str(demo_id("produto", "TAPIOCA"))


class Clock:
    def __init__(self):
        self.now = datetime.now(UTC)

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += timedelta(seconds=seconds)


@pytest.fixture(scope="module")
def commerce_db(database):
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
def app(commerce_db):
    engine, settings = commerce_db
    settings = settings.model_copy(
        update={
            "stock_reservation_minutes": 1,
            "payment_reconciliation_grace_seconds": 15,
        }
    )
    return create_app(settings, engine=engine, clock=Clock(), start_reconciler=False)


@pytest.fixture
def client(app):
    with TestClient(app) as http:
        yield http


def auth(client, name="cliente"):
    response = client.post(
        "/api/v1/auth/login", json={"email": f"{name}@example.com", "senha": PASSWORD}
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['accessToken']}"}


def command_headers(token, key=None):
    return token | {"Idempotency-Key": key or str(uuid4())}


def order(
    client, token, *, unit=RECIFE, product=CUSCUZ, qty=1, channel="APP", key=None
):
    return client.post(
        "/api/v1/pedidos",
        headers=command_headers(token, key),
        json={
            "unidadeId": unit,
            "canalPedido": channel,
            "itens": [{"produtoId": product, "quantidade": qty}],
        },
    )


def pay(client, token, pedido, key=None):
    return client.post(
        f"/api/v1/pedidos/{pedido}/pagamentos", headers=command_headers(token, key)
    )


def status(client, token, pedido, target):
    return client.patch(
        f"/api/v1/pedidos/{pedido}/status", headers=token, json={"status": target}
    )


def balance(client, token, product, unit=RECIFE):
    response = client.get(
        f"/api/v1/unidades/{unit}/estoques",
        headers=token,
        params={"produtoId": product},
    )
    assert response.status_code == 200, response.text
    return response.json()["items"][0]


def add_product(client, qty=1):
    admin = auth(client, "matriz")
    created = client.post(
        "/api/v1/produtos",
        headers=admin,
        json={"sku": f"T-{uuid4().hex.upper()}", "nome": "Produto de teste"},
    )
    assert created.status_code == 201, created.text
    product = created.json()["id"]
    response = client.put(
        f"/api/v1/unidades/{RECIFE}/cardapio/{product}",
        headers=admin,
        json={"preco": "9.90"},
    )
    assert response.status_code == 200, response.text
    response = client.post(
        f"/api/v1/unidades/{RECIFE}/estoques/movimentacoes",
        headers=command_headers(admin),
        json={
            "produtoId": product,
            "tipo": "ENTRADA",
            "quantidade": qty,
            "motivo": "REPOSICAO",
        },
    )
    assert response.status_code == 201, response.text
    return product


def test_menus_are_local_and_paginated(client):
    units = client.get("/api/v1/unidades", params={"regiao": "PE", "limit": 1}).json()
    assert units["total"] == 2 and len(units["items"]) == 1
    recife = client.get(f"/api/v1/unidades/{RECIFE}/cardapio").json()
    caruaru = client.get(f"/api/v1/unidades/{CARUARU}/cardapio").json()
    assert any(row["produtoId"] == TAPIOCA for row in recife["items"])
    assert all(row["produtoId"] != TAPIOCA for row in caruaru["items"])
    assert (
        next(row["preco"] for row in recife["items"] if row["produtoId"] == CUSCUZ)
        == "12.90"
    )
    assert (
        next(row["preco"] for row in caruaru["items"] if row["produtoId"] == CUSCUZ)
        == "10.90"
    )
    unavailable = client.get(
        f"/api/v1/unidades/{RECIFE}/cardapio", params={"disponivel": False}
    ).json()
    assert unavailable["total"] >= 1 and not any(
        row["disponivel"] for row in unavailable["items"]
    )


def test_catalog_admin_operations_and_unit_scope(client):
    manager = auth(client, "gerente-caruaru")
    admin = auth(client, "matriz")
    assert client.get("/api/v1/produtos", headers=manager).status_code == 403
    assert (
        client.get(f"/api/v1/unidades/{RECIFE}/estoques", headers=manager).status_code
        == 404
    )
    assert (
        client.put(
            f"/api/v1/unidades/{RECIFE}/cardapio/{CUSCUZ}",
            headers=manager,
            json={"preco": "1.50"},
        ).status_code
        == 404
    )
    temporary = client.post(
        "/api/v1/unidades",
        headers=admin,
        json={"nome": "Unidade temporária", "regiao": "PB"},
    )
    assert temporary.status_code == 201, temporary.text
    unit = temporary.json()["id"]
    updated = client.put(
        f"/api/v1/unidades/{unit}",
        headers=admin,
        json={"nome": "Unidade temporária", "regiao": "PB", "ativo": False},
    )
    assert updated.status_code == 200
    assert client.get(f"/api/v1/unidades/{unit}/cardapio").status_code == 404


def test_adjustment_is_idempotent_and_cannot_sell_reserved_stock(client):
    product = add_product(client, 2)
    manager = auth(client, "gerente")
    assert order(client, auth(client), product=product).status_code == 201
    path = f"/api/v1/unidades/{RECIFE}/estoques/movimentacoes"
    body = {
        "produtoId": product,
        "tipo": "SAIDA",
        "quantidade": 2,
        "motivo": "INVENTARIO",
    }
    assert (
        client.post(path, headers=command_headers(manager), json=body).json()["error"]
        == "ESTOQUE_INSUFICIENTE"
    )
    body["quantidade"] = 1
    headers = command_headers(manager)
    first = client.post(path, headers=headers, json=body)
    assert first.status_code == 201, first.text
    assert client.post(path, headers=headers, json=body).json() == first.json()
    assert balance(client, manager, product)["disponivel"] == 0
    listed = client.get(path, headers=manager, params={"produtoId": product}).json()[
        "items"
    ]
    assert {row["tipo"] for row in listed} == {"ADJUST_IN", "RESERVE", "ADJUST_OUT"}


def test_adjustment_above_storage_limit_is_a_conflict(client, commerce_db):
    product = add_product(client)
    engine, _ = commerce_db
    with engine.begin() as connection:
        connection.execute(
            update(StockRow)
            .where(
                StockRow.unit_id == UUID(RECIFE), StockRow.product_id == UUID(product)
            )
            .values(on_hand=2_147_483_647)
        )
    manager = auth(client, "gerente")
    path = f"/api/v1/unidades/{RECIFE}/estoques/movimentacoes"
    response = client.post(
        path,
        headers=command_headers(manager),
        json={
            "produtoId": product,
            "tipo": "ENTRADA",
            "quantidade": 1,
            "motivo": "REPOSICAO",
        },
    )
    assert response.status_code == 409
    assert response.json()["error"] == "LIMITE_DE_ESTOQUE"
    assert balance(client, manager, product)["saldoFisico"] == 2_147_483_647
    movements = client.get(path, headers=manager, params={"produtoId": product})
    assert movements.json()["total"] == 1


def test_catalog_rejects_null_characters_before_persistence(client):
    admin = auth(client, "matriz")
    invalid_name = client.post(
        "/api/v1/unidades",
        headers=admin,
        json={"nome": "Unidade\u0000de teste", "regiao": "PE"},
    )
    invalid_region = client.get("/api/v1/unidades", params={"regiao": "P\u0000E"})
    invalid_action = client.get(
        "/api/v1/auditorias", headers=admin, params={"acao": "CRIAR\u0000PEDIDO"}
    )
    for response, field in (
        (invalid_name, "nome"),
        (invalid_region, "regiao"),
        (invalid_action, "acao"),
    ):
        assert response.status_code == 422
        assert response.json()["details"][0]["field"] == field


def test_order_validation_and_snapshot(client):
    token = auth(client)
    product = add_product(client, 2)
    assert order(client, token, unit=str(uuid4())).status_code == 404
    assert order(client, token, product=str(uuid4())).status_code == 404
    assert (
        order(client, token, unit=CARUARU, product=TAPIOCA).json()["error"]
        == "OFERTA_INDISPONIVEL"
    )
    for invalid in (None, "SMS"):
        payload = {
            "unidadeId": RECIFE,
            "itens": [{"produtoId": product, "quantidade": 1}],
        }
        if invalid is not None:
            payload["canalPedido"] = invalid
        error = client.post(
            "/api/v1/pedidos", headers=command_headers(token), json=payload
        )
        assert (
            error.status_code == 422
            and error.json()["details"][0]["field"] == "canalPedido"
        )
    assert order(client, token, channel="TOTEM").status_code == 403
    assert (
        order(client, token, product=product, qty=3).json()["error"]
        == "ESTOQUE_INSUFICIENTE"
    )
    key = str(uuid4())
    created = order(client, token, product=product, key=key)
    assert created.status_code == 201, created.text
    saved = created.json()
    assert saved["total"] == "9.90" and saved["itens"][0]["precoUnitario"] == "9.90"
    assert (
        client.put(
            f"/api/v1/unidades/{RECIFE}/cardapio/{product}",
            headers=auth(client, "gerente"),
            json={"preco": "21.00"},
        ).status_code
        == 200
    )
    assert order(client, token, product=product, key=key).json() == saved
    assert (
        order(client, token, product=product, qty=2, key=key).json()["error"]
        == "CHAVE_JA_UTILIZADA"
    )
    assert (
        client.get(f"/api/v1/pedidos/{saved['id']}", headers=token).json()["total"]
        == "9.90"
    )
    assert order(client, token, product=product).json()["total"] == "21.00"


def test_multi_item_reservation_rolls_back_if_one_item_fails(client):
    product = add_product(client)
    manager = auth(client, "gerente")
    payload = {
        "unidadeId": RECIFE,
        "canalPedido": "WEB",
        "itens": [
            {"produtoId": product, "quantidade": 1},
            {"produtoId": CUSCUZ, "quantidade": 100000},
        ],
    }
    rejected = client.post(
        "/api/v1/pedidos", headers=command_headers(auth(client)), json=payload
    )
    assert rejected.status_code == 409, rejected.text
    stock = balance(client, manager, product)
    assert stock["reservado"] == 0 and stock["saldoFisico"] == 1


def test_concurrent_orders_never_reserve_more_than_stock(client):
    token = auth(client)
    product = add_product(client)
    barrier = Barrier(2)

    def buy():
        barrier.wait(timeout=5)
        return order(client, token, product=product)

    with ThreadPoolExecutor(max_workers=2) as pool:
        replies = [
            future.result(timeout=10) for future in [pool.submit(buy), pool.submit(buy)]
        ]
    assert sorted(reply.status_code for reply in replies) == [201, 409], [
        r.text for r in replies
    ]
    assert (
        next(r for r in replies if r.status_code == 409).json()["error"]
        == "ESTOQUE_INSUFICIENTE"
    )
    assert balance(client, auth(client, "gerente"), product)["reservado"] == 1


def test_anonymous_channels_and_visibility(client):
    clerk = auth(client, "atendente")
    terminal = auth(client, "totem")
    counter = order(client, clerk, channel="BALCAO")
    kiosk = order(client, terminal, channel="TOTEM")
    assert (counter.status_code, kiosk.status_code) == (201, 201), (
        counter.text,
        kiosk.text,
    )
    assert "clienteId" not in counter.json() and "clienteId" not in kiosk.json()
    kiosk_id = kiosk.json()["id"]
    assert (
        client.get(f"/api/v1/pedidos/{kiosk_id}", headers=terminal).status_code == 200
    )
    assert (
        client.get(
            f"/api/v1/pedidos/{counter.json()['id']}", headers=terminal
        ).status_code
        == 404
    )
    assert client.get("/api/v1/pedidos", headers=terminal).status_code == 403
    listed = client.get(
        "/api/v1/pedidos",
        headers=auth(client, "gerente"),
        params={"canalPedido": "TOTEM"},
    )
    assert kiosk_id in {item["id"] for item in listed.json()["items"]}
    assert {item["canalPedido"] for item in listed.json()["items"]} == {"TOTEM"}
    for name in ("gerente-caruaru", "cliente"):
        assert (
            client.get(
                f"/api/v1/pedidos/{kiosk_id}", headers=auth(client, name)
            ).status_code
            == 404
        )
    own = order(client, auth(client)).json()["id"]
    assert (
        client.get(
            f"/api/v1/pedidos/{own}", headers=auth(client, "recusa-aprova")
        ).status_code
        == 404
    )


def test_payment_to_delivery_history_and_audit(client):
    customer = auth(client)
    kitchen = auth(client, "cozinha")
    clerk = auth(client, "atendente")
    manager = auth(client, "gerente")
    product = add_product(client)
    created = order(client, customer, product=product).json()
    order_id = created["id"]
    assert balance(client, manager, product)["reservado"] == 1
    paid = pay(client, customer, order_id)
    assert paid.status_code == 201 and paid.json()["resultado"] == "APROVADO", paid.text
    assert balance(client, manager, product)["saldoFisico"] == 0
    assert balance(client, manager, product)["reservado"] == 0
    assert status(client, kitchen, order_id, "PRONTO").status_code == 409
    assert status(client, customer, order_id, "EM_PREPARO").status_code == 403
    assert (
        status(
            client, auth(client, "cozinha-caruaru"), order_id, "EM_PREPARO"
        ).status_code
        == 404
    )
    preparing = status(client, kitchen, order_id, "EM_PREPARO").json()
    assert (
        preparing["status"] == "EM_PREPARO"
        and "total" not in preparing
        and "precoUnitario" not in preparing["itens"][0]
    )
    assert status(client, kitchen, order_id, "PRONTO").json()["status"] == "PRONTO"
    assert status(client, clerk, order_id, "ENTREGUE").json()["status"] == "ENTREGUE"
    history = client.get(
        f"/api/v1/pedidos/{order_id}/historico", headers=customer
    ).json()["items"]
    assert [row["para"] for row in history] == [
        "AGUARDANDO_PAGAMENTO",
        "PAGAMENTO_APROVADO",
        "EM_PREPARO",
        "PRONTO",
        "ENTREGUE",
    ]
    events = client.get(
        "/api/v1/auditorias",
        headers=manager,
        params={"recursoId": order_id, "limit": 100},
    )
    assert events.status_code == 200 and "@" not in events.text
    assert {row["acao"] for row in events.json()["items"]} >= {
        "CRIAR_PEDIDO",
        "RESERVAR_ESTOQUE",
        "BAIXAR_ESTOQUE",
        "RESULTADO_PAGAMENTO",
        "MUDAR_STATUS",
    }
    foreign = client.get(
        "/api/v1/auditorias",
        headers=auth(client, "gerente-caruaru"),
        params={"recursoId": order_id},
    )
    assert all(row["unidadeId"] == CARUARU for row in foreign.json()["items"])


@pytest.mark.parametrize(
    "scenario, final_result, final_status",
    [
        ("recusa-aprova", "APROVADO", "PAGAMENTO_APROVADO"),
        ("duas-recusas", "RECUSADO", "CANCELADO"),
    ],
)
def test_second_attempt_and_replay(client, scenario, final_result, final_status):
    token = auth(client, scenario)
    manager = auth(client, "gerente")
    product = add_product(client)
    order_id = order(client, token, product=product).json()["id"]
    first_key = str(uuid4())
    first = pay(client, token, order_id, first_key)
    assert first.status_code == 201, first.text
    assert (
        first.json()["resultado"] == "RECUSADO" and first.json()["podeTentarNovamente"]
    )
    assert balance(client, manager, product)["reservado"] == 1
    assert pay(client, token, order_id, first_key).json() == first.json()
    second = pay(client, token, order_id)
    assert second.status_code == 201 and second.json()["numeroTentativa"] == 2, (
        second.text
    )
    assert (
        second.json()["resultado"] == final_result
        and second.json()["statusPedido"] == final_status
    )
    stock = balance(client, manager, product)
    assert stock["reservado"] == 0 and stock["saldoFisico"] == (
        0 if final_result == "APROVADO" else 1
    )
    assert pay(client, token, order_id).status_code == 409


def test_duplicate_concurrent_payment_consumes_once(client, commerce_db):
    engine, _ = commerce_db
    token = auth(client)
    product = add_product(client)
    order_id = order(client, token, product=product).json()["id"]
    key = str(uuid4())
    barrier = Barrier(2)

    def charge():
        barrier.wait(timeout=5)
        return pay(client, token, order_id, key)

    with ThreadPoolExecutor(max_workers=2) as pool:
        replies = [
            future.result(timeout=10)
            for future in [pool.submit(charge), pool.submit(charge)]
        ]
    assert [r.status_code for r in replies] == [201, 201], [r.text for r in replies]
    assert replies[0].json() == replies[1].json()
    with engine.connect() as conn:
        assert (
            conn.scalar(
                select(func.count())
                .select_from(PaymentRow)
                .where(PaymentRow.order_id == UUID(order_id))
            )
            == 1
        )
        assert (
            conn.scalar(
                select(func.count())
                .select_from(MovementRow)
                .where(
                    MovementRow.order_id == UUID(order_id), MovementRow.kind == "SALE"
                )
            )
            == 1
        )


def test_cancel_releases_and_expiration_is_configurable(client, app):
    customer = auth(client)
    manager = auth(client, "gerente")
    product = add_product(client)
    first = order(client, customer, product=product).json()["id"]
    cancellation = client.post(
        f"/api/v1/pedidos/{first}/cancelamentos",
        headers=customer,
        json={"motivo": "DESISTENCIA"},
    )
    assert (
        cancellation.status_code == 201 and cancellation.json()["status"] == "CANCELADO"
    )
    assert balance(client, manager, product)["disponivel"] == 1
    second = order(client, customer, product=product).json()
    assert (
        datetime.fromisoformat(second["expiraEm"])
        - datetime.fromisoformat(second["createdAt"])
    ).total_seconds() == 60
    app.state.clock.advance(61)
    app.state.payments.reconcile_due()
    assert (
        client.get(f"/api/v1/pedidos/{second['id']}", headers=customer).json()["status"]
        == "CANCELADO"
    )
    assert balance(client, manager, product)["disponivel"] == 1


def test_unavailable_transport_allows_same_attempt_retry(client):
    token = auth(client, "indisponivel")
    order_id = order(client, token).json()["id"]
    key = str(uuid4())
    assert pay(client, token, order_id, key).status_code == 503
    assert pay(client, token, order_id).json()["error"] == "OPERACAO_EM_ANDAMENTO"
    retry = pay(client, token, order_id, key)
    assert (
        retry.status_code == 201
        and retry.json()["numeroTentativa"] == 1
        and retry.json()["resultado"] == "APROVADO"
    )


def test_lost_response_reconciles_stored_approval_after_expiry(client, app):
    token = auth(client, "timeout-depois")
    manager = auth(client, "gerente")
    product = add_product(client)
    order_id = order(client, token, product=product).json()["id"]
    key = str(uuid4())
    assert pay(client, token, order_id, key).status_code == 504
    assert balance(client, manager, product)["reservado"] == 1
    app.state.payments.gateway = PostgresMockGateway(
        app.state.session_factory, app.state.clock
    )
    app.state.clock.advance(61)
    app.state.payments.reconcile_due()
    replay = pay(client, token, order_id, key)
    assert replay.status_code == 201 and replay.json()["resultado"] == "APROVADO", (
        replay.text
    )
    assert balance(client, manager, product)["saldoFisico"] == 0


def test_cancel_and_duplicate_compete_with_active_payment(client, app, monkeypatch):
    token = auth(client)
    product = add_product(client)
    order_id = order(client, token, product=product).json()["id"]
    key = str(uuid4())
    dispatch_open = Event()
    release = Event()
    gateway = app.state.payments.gateway
    original_send = gateway.request

    def hold_first_send(dispatch):
        if dispatch.dispatch_number == 1:
            dispatch_open.set()
            if not release.wait(8):
                raise RuntimeError("A tentativa não foi liberada pelo teste")
        return original_send(dispatch)

    monkeypatch.setattr(gateway, "request", hold_first_send)
    with ThreadPoolExecutor(max_workers=1) as pool:
        running = pool.submit(pay, client, token, order_id, key)
        try:
            assert dispatch_open.wait(5)
            cancel = client.post(
                f"/api/v1/pedidos/{order_id}/cancelamentos",
                headers=token,
                json={"motivo": "DESISTENCIA"},
            )
            assert (
                cancel.status_code == 409
                and cancel.json()["error"] == "OPERACAO_EM_ANDAMENTO"
            )
            duplicate = pay(client, token, order_id, key)
            assert (
                duplicate.status_code == 201
                and duplicate.json()["resultado"] == "APROVADO"
            ), duplicate.text
        finally:
            release.set()
        first = running.result(timeout=10)
    assert first.status_code == 201 and first.json() == duplicate.json()
    stock = balance(client, auth(client, "gerente"), product)
    assert stock["reservado"] == stock["saldoFisico"] == 0


def test_background_worker_runs_reconciliation_and_stops(commerce_db):
    engine, settings = commerce_db
    settings = settings.model_copy(
        update={
            "stock_reservation_minutes": 1,
            "payment_reconciliation_interval_seconds": 1,
        }
    )
    clock = Clock()
    application = create_app(settings, engine=engine, clock=clock)
    with TestClient(application) as http:
        actor = auth(http)
        product = add_product(http)
        created = order(http, actor, product=product)
        assert created.status_code == 201, created.text
        path = f"/api/v1/pedidos/{created.json()['id']}"
        clock.advance(61)
        for _ in range(20):
            if http.get(path, headers=actor).json()["status"] == "CANCELADO":
                break
            Event().wait(0.15)
        else:
            pytest.fail("A varredura não cancelou o pedido vencido")


def test_unprocessed_reference_sealed_and_late_approval_fenced(
    client, app, commerce_db
):
    engine, _ = commerce_db
    token = auth(client, "timeout-antes")
    manager = auth(client, "gerente")
    product = add_product(client)
    order_id = UUID(order(client, token, product=product).json()["id"])
    key = str(uuid4())
    assert pay(client, token, str(order_id), key).status_code == 504
    blocked = client.post(
        f"/api/v1/pedidos/{order_id}/cancelamentos",
        headers=token,
        json={"motivo": "DESISTENCIA"},
    )
    assert (
        blocked.status_code == 409
        and blocked.json()["error"] == "OPERACAO_EM_ANDAMENTO"
    )
    app.state.clock.advance(61)
    app.state.payments.reconcile_due()
    assert balance(client, manager, product)["reservado"] == 1
    app.state.clock.advance(15)
    app.state.payments.reconcile_due()
    settled = pay(client, token, str(order_id), key)
    assert (
        settled.status_code == 201 and settled.json()["resultado"] == "NAO_PROCESSADO"
    ), settled.text
    assert settled.json()["statusPedido"] == "CANCELADO"
    assert balance(client, manager, product)["disponivel"] == 1
    with engine.connect() as conn:
        attempt = conn.execute(
            select(PaymentRow.__table__).where(PaymentRow.order_id == order_id)
        ).one()
    dispatch = Dispatch(
        order_id,
        attempt.id,
        attempt.reference,
        1,
        2,
        Decimal("9.90"),
        attempt.reconcile_by,
        None,
    )
    # Mesmo um envio que já havia ultrapassado a checagem de horário encontra a referência selada.
    app.state.clock.now = attempt.reconcile_by - timedelta(seconds=1)
    assert app.state.payments.gateway.request(dispatch) == AttemptStatus.NOT_PROCESSED
    assert balance(client, manager, product)["saldoFisico"] == 1
