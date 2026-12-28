"""Exemplos sintéticos exibidos pelo Swagger junto às operações HTTP."""

from fastapi import FastAPI

from raizes.domain.demo import demo_id
from raizes.domain.loyalty import BENEFIT, PURPOSE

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


def register_examples(app: FastAPI) -> None:
    original_openapi = app.openapi

    def openapi():
        schema = original_openapi()
        for (path, method), example in REQUEST_EXAMPLES.items():
            body = schema["paths"]["/api/v1" + path][method]["requestBody"]
            body["content"]["application/json"]["example"] = example
        return schema

    app.openapi = openapi
