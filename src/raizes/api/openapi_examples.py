"""Exemplos sintéticos exibidos pelo Swagger junto às operações HTTP."""

from fastapi import FastAPI

from raizes.domain.commerce import AttemptStatus, OrderStatus
from raizes.domain.demo import demo_id
from raizes.domain.loyalty import BENEFIT, NOTICE, PURPOSE

RECIFE_ID = str(demo_id("unidade", "recife"))
CUSCUZ_ID = str(demo_id("produto", "CUSCUZ"))
UNIT_INPUT = {"nome": "Recife Centro", "regiao": "PE", "ativo": True}
PRODUCT_EDIT = {"nome": "Bolo de milho", "ativo": True}
PRODUCT_INPUT = {"sku": "BOLO-MILHO-DEMO", **PRODUCT_EDIT}
OFFER_INPUT = {"preco": "12.90", "ativo": True}
CONSENT_INPUT = {
    "finalidade": PURPOSE,
    "decisao": "CONCEDER",
    "versaoAviso": "2026-01",
}

REQUEST_EXAMPLES = {
    ("/usuarios", "post"): {
        "email": "novo-cliente@example.com",
        "senha": "senha-ficticia-exemplo-2026",
    },
    ("/auth/login", "post"): {
        "email": "cliente@example.com",
        "senha": "use-a-senha-do-seed",
    },
    ("/unidades", "post"): UNIT_INPUT,
    ("/unidades/{unidadeId}", "put"): UNIT_INPUT,
    ("/produtos", "post"): PRODUCT_INPUT,
    ("/produtos/{produtoId}", "put"): PRODUCT_EDIT,
    ("/unidades/{unidadeId}/cardapio/{produtoId}", "put"): OFFER_INPUT,
    ("/unidades/{unidadeId}/estoques/movimentacoes", "post"): {
        "produtoId": CUSCUZ_ID,
        "tipo": "ENTRADA",
        "quantidade": 10,
        "motivo": "REPOSICAO",
    },
    ("/pedidos", "post"): {
        "unidadeId": RECIFE_ID,
        "canalPedido": "APP",
        "itens": [{"produtoId": CUSCUZ_ID, "quantidade": 2}],
    },
    ("/pedidos/{pedidoId}/status", "patch"): {"status": "EM_PREPARO"},
    ("/pedidos/{pedidoId}/cancelamentos", "post"): {"motivo": "DESISTENCIA"},
    ("/usuarios/me/consentimentos", "post"): CONSENT_INPUT,
    ("/fidelidade/resgates", "post"): {"beneficio": BENEFIT},
}

CUSTOMER_ID = str(demo_id("principal", "cliente"))
ORDER_ID = str(demo_id("pedido", "exemplo"))
MOMENT = "2026-01-01T12:00:00Z"
CUSTOMER = {"id": CUSTOMER_ID, "perfil": "CLIENTE"}
UNIT = {"id": RECIFE_ID, **UNIT_INPUT}
PRODUCT = {"id": str(demo_id("produto", PRODUCT_INPUT["sku"])), **PRODUCT_INPUT}
OFFER = {
    "produtoId": CUSCUZ_ID,
    "nome": "Cuscuz com manteiga de garrafa",
    "preco": OFFER_INPUT["preco"],
    "disponivel": True,
}
STOCK = {"produtoId": CUSCUZ_ID, "saldoFisico": 20, "reservado": 4, "disponivel": 16}
MOVEMENT = {
    "id": str(demo_id("movimento", "venda")),
    "produtoId": CUSCUZ_ID,
    "pedidoId": ORDER_ID,
    "tipo": "SALE",
    "quantidade": 2,
    "motivo": "PAGAMENTO_APROVADO",
    "ocorreuEm": MOMENT,
}
ORDER = {
    "id": ORDER_ID,
    "unidadeId": RECIFE_ID,
    "clienteId": CUSTOMER_ID,
    "canalPedido": "APP",
    "status": OrderStatus.WAITING.value,
    "total": "25.80",
    "itens": [{"produtoId": CUSCUZ_ID, "quantidade": 2, "precoUnitario": "12.90"}],
    "createdAt": MOMENT,
    "expiraEm": "2026-01-01T12:10:00Z",
}
PAYMENT = {
    "id": str(demo_id("pagamento", "exemplo")),
    "pedidoId": ORDER_ID,
    "numeroTentativa": 1,
    "resultado": "APROVADO",
    "statusPedido": OrderStatus.PAID.value,
    "podeTentarNovamente": False,
}
CONSENT_EVENT = {
    "id": str(demo_id("consentimento", "exemplo")),
    **CONSENT_INPUT,
    "ocorreuEm": MOMENT,
}
POINTS = {
    "id": str(demo_id("pontos", "credito")),
    "tipo": "CREDITO",
    "pontos": 25,
    "pedidoId": ORDER_ID,
    "beneficio": None,
    "ocorreuEm": MOMENT,
}
OPERATIONS = {
    "escopo": "UNIDADE",
    "unidadeId": RECIFE_ID,
    "inicio": "2026-01-01T00:00:00Z",
    "fim": "2026-01-02T00:00:00Z",
    "canalPedido": None,
    "pedidos": 1,
    "vendasConcluidas": 1,
    "valorVendasConcluidas": "25.80",
    "ticketMedio": "25.80",
    "porStatus": {
        state.value: int(state == OrderStatus.DELIVERED) for state in OrderStatus
    },
    "porCanal": [
        {
            "canalPedido": "APP",
            "pedidos": 1,
            "participacaoPct": "100.00",
            "vendasConcluidas": 1,
            "valorVendasConcluidas": "25.80",
        }
    ],
    "cancelados": 0,
    "taxaCancelamentoPct": "0.00",
    "tempoMedioProcessamentoSegundos": None,
    "amostraTempoProcessamento": 1,
    "amostraMinimaTempoProcessamento": 5,
    "produtosMaisVendidos": [
        {
            "produtoId": CUSCUZ_ID,
            "nome": OFFER["nome"],
            "quantidade": 2,
            "valorVendasConcluidas": "25.80",
        }
    ],
    "pagamentos": {
        "tentativas": 1,
        "aprovadas": 1,
        "recusadas": 0,
        "porEstadoTentativa": {
            state.value: int(state == AttemptStatus.APPROVED) for state in AttemptStatus
        },
        "taxaRecusaPct": "0.00",
        "eventosTimeout": 0,
        "eventosIndisponibilidade": 0,
    },
}


def _page(item):
    return {"items": [item], "page": 1, "limit": 20, "total": 1}


RESPONSE_EXAMPLES = {
    ("/api/v1/usuarios", "post", "201"): CUSTOMER,
    ("/api/v1/auth/login", "post", "200"): {
        "accessToken": "token-sintetico",
        "tokenType": "Bearer",
        "expiresIn": 1800,
    },
    ("/api/v1/usuarios/me", "get", "200"): CUSTOMER | {"unidadeId": None},
    ("/api/v1/unidades", "get", "200"): _page(UNIT),
    ("/api/v1/unidades", "post", "201"): UNIT,
    ("/api/v1/unidades/{unidadeId}", "put", "200"): UNIT,
    ("/api/v1/produtos", "get", "200"): _page(PRODUCT),
    ("/api/v1/produtos", "post", "201"): PRODUCT,
    ("/api/v1/produtos/{produtoId}", "put", "200"): PRODUCT,
    ("/api/v1/unidades/{unidadeId}/cardapio", "get", "200"): _page(OFFER),
    ("/api/v1/unidades/{unidadeId}/cardapio/{produtoId}", "put", "200"): OFFER
    | {"ativo": True},
    ("/api/v1/unidades/{unidadeId}/estoques", "get", "200"): _page(STOCK),
    ("/api/v1/unidades/{unidadeId}/estoques/movimentacoes", "get", "200"): _page(
        MOVEMENT
    ),
    ("/api/v1/unidades/{unidadeId}/estoques/movimentacoes", "post", "201"): MOVEMENT
    | {
        "id": str(demo_id("movimento", "reposicao")),
        "pedidoId": None,
        "tipo": "ENTRADA",
        "quantidade": 10,
        "motivo": "REPOSICAO",
        "disponivel": 26,
    },
    ("/api/v1/auditorias", "get", "200"): _page(
        {
            "id": str(demo_id("auditoria", "exemplo")),
            "unidadeId": RECIFE_ID,
            "recursoId": ORDER_ID,
            "tipoRecurso": "PEDIDO",
            "acao": "CRIAR_PEDIDO",
            "resultado": "SUCESSO",
            "requestId": str(demo_id("requisicao", "exemplo")),
            "ocorreuEm": MOMENT,
        }
    ),
    ("/api/v1/pedidos", "post", "201"): ORDER,
    ("/api/v1/pedidos", "get", "200"): _page(ORDER),
    ("/api/v1/pedidos/{pedidoId}", "get", "200"): ORDER,
    ("/api/v1/pedidos/{pedidoId}/historico", "get", "200"): _page(
        {
            "de": OrderStatus.WAITING.value,
            "para": OrderStatus.PAID.value,
            "motivo": "PAGAMENTO_APROVADO",
            "ocorreuEm": MOMENT,
        }
    ),
    ("/api/v1/pedidos/{pedidoId}/status", "patch", "200"): {
        "id": ORDER_ID,
        "unidadeId": RECIFE_ID,
        "canalPedido": "APP",
        "status": OrderStatus.PREPARING.value,
        "itens": [{"produtoId": CUSCUZ_ID, "quantidade": 2}],
    },
    ("/api/v1/pedidos/{pedidoId}/cancelamentos", "post", "201"): {
        "pedidoId": ORDER_ID,
        "status": OrderStatus.CANCELED.value,
        "motivo": "DESISTENCIA",
    },
    ("/api/v1/pedidos/{pedidoId}/pagamentos", "post", "201"): PAYMENT,
    ("/api/v1/usuarios/me/consentimentos/atual", "get", "200"): {
        "finalidade": PURPOSE,
        "estado": "ATIVO",
        "versaoVigente": CONSENT_INPUT["versaoAviso"],
        "aviso": NOTICE,
        "ultimoEvento": CONSENT_EVENT,
    },
    ("/api/v1/usuarios/me/consentimentos", "get", "200"): _page(CONSENT_EVENT),
    ("/api/v1/usuarios/me/consentimentos", "post", "201"): CONSENT_EVENT,
    ("/api/v1/fidelidade/saldo", "get", "200"): {
        "saldo": 25,
        "participante": True,
        "custoResgate": 10,
        "beneficio": BENEFIT,
    },
    ("/api/v1/fidelidade/movimentacoes", "get", "200"): _page(POINTS),
    ("/api/v1/fidelidade/resgates", "post", "201"): POINTS
    | {
        "id": str(demo_id("pontos", "resgate")),
        "tipo": "RESGATE",
        "pontos": -10,
        "pedidoId": None,
        "beneficio": BENEFIT,
        "saldoAposResgate": 15,
    },
    ("/api/v1/indicadores/operacao", "get", "200"): OPERATIONS,
    ("/api/v1/indicadores/estoque", "get", "200"): _page(
        STOCK
        | {"unidadeId": RECIFE_ID, "nome": OFFER["nome"], "situacao": "DISPONIVEL"}
    )
    | {
        "escopo": "UNIDADE",
        "unidadeId": RECIFE_ID,
        "produtoId": CUSCUZ_ID,
        "observadoEm": MOMENT,
        "limiar": 5,
        "situacao": None,
        "ofertas": 1,
        "ofertasIndisponiveis": 0,
        "ofertasCriticas": 0,
        "saldoFisico": 20,
        "reservado": 4,
        "disponivel": 16,
    },
    ("/health/live", "get", "200"): {"status": "ok"},
    ("/health/ready", "get", "200"): {"status": "ok"},
}


def register_examples(app: FastAPI) -> None:
    original_openapi = app.openapi

    def openapi():
        schema = original_openapi()
        for (path, method), example in REQUEST_EXAMPLES.items():
            body = schema["paths"]["/api/v1" + path][method]["requestBody"]
            body["content"]["application/json"]["example"] = example
        for (path, method, status), example in RESPONSE_EXAMPLES.items():
            response = schema["paths"][path][method]["responses"][status]
            response["content"]["application/json"]["example"] = example
        return schema

    app.openapi = openapi
