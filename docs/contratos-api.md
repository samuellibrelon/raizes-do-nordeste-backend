# Contratos da API

Base `/api/v1`. `{{unidadeId}}`, `{{produtoId}}` e `{{pedidoId}}` são variáveis de exemplo para UUIDs sintéticos. Horários seguem ISO 8601, valores monetários da resposta são strings decimais com duas casas e o cliente envia `Authorization: Bearer <token>` para rotas protegidas. Ausência de body nas consultas é intencional.

O Swagger e o [OpenAPI exportado](openapi.json) são gerados pelas rotas reais. Fora de `/api/v1`, `GET /health/live` responde `200 {"status":"ok"}` quando o processo está ativo. `GET /health/ready` retorna 200 quando o banco e as tabelas essenciais estão disponíveis e 503 padronizado caso contrário.

No [Swagger local](http://127.0.0.1:8000/docs), abra uma operação para consultar seu exemplo. A especificação inclui exemplos nos 13 corpos de requisição JSON e nas 32 respostas de sucesso. Os dados dos exemplos representam cenários sintéticos. Para testar o login, substitua a senha apresentada pela senha que foi usada no seed do seu ambiente.

## Recursos, comandos e permissões

| Método e rota | Finalidade e perfil | Caminho, consulta ou corpo | Sucesso | Falhas específicas |
| --- | --- | --- | --- | --- |
| `POST /usuarios` | Criar conta de cliente. Público | `Cadastro` | 201 `Conta` | 409 conta indisponível, 422 |
| `POST /auth/login` | Autenticar identidade humana ou técnica provisionada. Público | `Login` | 200 `Token` | 401 credenciais inválidas, 422 |
| `GET /usuarios/me` | Consultar perfil humano autenticado. Qualquer perfil humano | Sem parâmetros ou corpo | 200 `Perfil` | 401 token ausente, inválido ou principal inativo, 403 totem |
| `GET /unidades` | Listar unidades ativas. Público | `page`, `limit`, `regiao` | 200 página de `Unidade` | 422 |
| `POST /unidades` · `PUT /unidades/{unidadeId}` | Cadastrar ou editar unidade. Administrador | `UnidadeConfig` e UUID no PUT | 201 ou 200 `Unidade` | 404 unidade, 422 |
| `GET /produtos` | Consultar catálogo central. Administrador | `page`, `limit`, `ativo` | 200 página de `Produto` | 422 |
| `POST /produtos` · `PUT /produtos/{produtoId}` | Cadastrar SKU ou editar nome/ativação. Administrador | `ProdutoConfig` e UUID no PUT | 201 ou 200 `Produto` | 404 produto, 409 SKU existente, 422 |
| `GET /unidades/{unidadeId}/cardapio` | Consultar ofertas ativas e disponibilidade local. Público | UUID `unidadeId`, `page`, `limit`, `disponivel` | 200 página de `Oferta` | 404 unidade, 422 |
| `PUT /unidades/{unidadeId}/cardapio/{produtoId}` | Criar ou editar preço/ativação da oferta. Gerente da unidade ou administrador | UUIDs, `OfertaConfig` | 200 `Oferta` com `ativo` | 404 unidade/produto, 422 |
| `GET /unidades/{unidadeId}/estoques` | Consultar saldos. Gerente da unidade ou administrador | UUID `unidadeId`, `page`, `limit`, `produtoId` | 200 página de `Saldo` | 404 unidade, 422 |
| `GET /unidades/{unidadeId}/estoques/movimentacoes` | Consultar histórico de movimentos. Gerente da unidade ou administrador | UUID `unidadeId`, `page`, `limit`, `produtoId` | 200 página de `Movimento` | 404 unidade, 422 |
| `POST /unidades/{unidadeId}/estoques/movimentacoes` | Ajustar estoque. Gerente da unidade ou administrador | UUID `unidadeId`, `Ajuste`; chave idempotente | 201 `Movimento` | 404 produto/unidade/estoque, 409 saldo, limite ou chave, 422 |
| `POST /pedidos` | Criar pedido e reservar. Cliente, atendente ou totem, conforme canal | `NovoPedido`; chave idempotente | 201 `Pedido` | 404 unidade/produto, 409 estoque/oferta/chave, 422 |
| `GET /pedidos` | Listar pedidos visíveis. Cliente, atendente, cozinha, gerente ou administrador | `page`, `limit`, `canalPedido`, `status`, `unidadeId` | 200 página de `Pedido` ou `PedidoCozinha` | 422 |
| `GET /pedidos/{pedidoId}` | Consultar pedido visível. Cliente, atendente, cozinha, gerente, administrador ou totem | UUID `pedidoId` | 200 `Pedido` ou `PedidoCozinha` | 404 pedido, 422 |
| `GET /pedidos/{pedidoId}/historico` | Consultar mudanças de status de pedido visível | UUID `pedidoId`, `page`, `limit` | 200 página de `TransicaoRegistrada` | 404 pedido, 422 |
| `POST /pedidos/{pedidoId}/pagamentos` | Iniciar ou retomar uma tentativa mock. Cliente titular, atendente de balcão ou totem conforme matriz | UUID `pedidoId`; sem corpo; chave idempotente | 201 `Pagamento`, mesmo em recusa comercial | 404 pedido, 409 estado/prazo/chave, 422, 503 gateway indisponível, 504 timeout |
| `PATCH /pedidos/{pedidoId}/status` | Alterar preparo/entrega. Cozinha ou atendente conforme transição | UUID `pedidoId`, `Transicao` | 200 `PedidoCozinha` ou `Pedido` | 404 pedido, 409 transição, 422 |
| `POST /pedidos/{pedidoId}/cancelamentos` | Cancelar pedido elegível. Titular, gerente da unidade ou administrador | UUID `pedidoId`, `Cancelamento` | 201 `CancelamentoRegistrado` | 404 pedido, 409 transição/tentativa aberta, 422 |
| `GET /usuarios/me/consentimentos/atual` | Consultar aviso vigente e adesão própria. Cliente | Sem parâmetros | 200 `finalidade`, `estado`, `versaoVigente`, `aviso`, `ultimoEvento` opcional | 401, 403 |
| `GET /usuarios/me/consentimentos` | Consultar histórico próprio de adesão. Cliente | `page`, `limit` | 200 página de `Consentimento`, mais recente primeiro | 401, 403, 422 |
| `POST /usuarios/me/consentimentos` | Gravar concessão ou revogação. Cliente | `EscolhaConsentimento` | 201 `Consentimento` | 401, 403, 409 aviso desatualizado/ação incompatível, 422 |
| `GET /fidelidade/saldo` | Consultar saldo próprio e disponibilidade do programa. Cliente | Sem parâmetros | 200 `saldo`, `participante`, `custoResgate`, `beneficio` | 401, 403 |
| `GET /fidelidade/movimentacoes` | Consultar histórico próprio, inclusive após revogar. Cliente | `page`, `limit` | 200 página de lançamentos com `tipo`, `pontos`, `pedidoId`, `beneficio`, `ocorreuEm` | 401, 403, 422 |
| `POST /fidelidade/resgates` | Resgatar benefício com consentimento vigente e saldo. Cliente | `{"beneficio":"BENEFICIO_DEMONSTRATIVO"}` e `Idempotency-Key` | 201 lançamento `RESGATE` e `saldoAposResgate` | 401, 403 consentimento, 409 saldo ou chave, 422 |
| `GET /auditorias` | Consultar eventos operacionais. Gerente da unidade ou administrador | `page`, `limit`, `unidadeId`, `recursoId`, `acao` | 200 página de `Evento` | 422 |
| `GET /indicadores/operacao` | Agregar pedidos, vendas, canais, tempo e pagamentos. Gerente da unidade ou administrador | `inicio`, `fim` com fuso, `escopo`, `unidadeId`, `canalPedido` | 200 indicadores do período | 401, 403 rede para gerente, 404 unidade, 422 período/filtros |
| `GET /indicadores/estoque` | Consultar posição de estoque. Gerente da unidade ou administrador | `escopo`, `unidadeId`, `produtoId`, `limiar`, `situacao`, `page`, `limit` | 200 resumo e página de ofertas | 401, 403 rede para gerente, 404 unidade, 422 |

Rotas protegidas retornam também 401 sem autenticação e 403 para função proibida. Rotas da fundação dependentes de banco retornam 503 se a conexão estiver indisponível. Consultas e operações pontuais em recursos fora do escopo retornam 404. `page` é inteiro ≥1, `limit` varia de 1 a 100, padrão 20. Pedidos são ordenados por `createdAt DESC` e ID como desempate. Páginas retornam `items`, `page`, `limit` e `total` calculado dentro do escopo. Exemplo de filtro `GET /api/v1/pedidos?canalPedido=TOTEM&status=AGUARDANDO_PAGAMENTO&page=1&limit=20`.

## Exemplos de corpos de requisição

| Nome | JSON ilustrativo |
| --- | --- |
| `Cadastro` e `Login` | `{"email":"cliente@example.com","senha":"Senha-ficticia-de-demo-123"}` |
| `UnidadeConfig` | `{"nome":"Recife Centro","regiao":"PE","ativo":true}` |
| `ProdutoConfig` | `{"sku":"TAPIOCA-COALHO","nome":"Tapioca de queijo coalho","ativo":true}`. No PUT, enviar apenas `nome` e `ativo`. |
| `OfertaConfig` | `{"preco":"12.90","ativo":true}` |
| `NovoPedido` | `{"unidadeId":"{{unidadeId}}","canalPedido":"APP","itens":[{"produtoId":"{{produtoId}}","quantidade":2}]}` |
| `Ajuste` | `{"produtoId":"{{produtoId}}","tipo":"ENTRADA","quantidade":10,"motivo":"REPOSICAO"}` |
| `Transicao` | `{"status":"EM_PREPARO"}`. Cozinha também pode enviar `PRONTO`. Atendente pode enviar `ENTREGUE`. |
| `Cancelamento` | `{"motivo":"DESISTENCIA"}`. Motivos fechados `DESISTENCIA` e `SOLICITACAO_OPERACIONAL`, conforme ator. |
| `EscolhaConsentimento` | `{"finalidade":"FIDELIZACAO","versaoAviso":"2026-01","decisao":"CONCEDER"}`. A concessão exige a versão consultada no aviso vigente. Para revogar, envie `{"finalidade":"FIDELIZACAO","decisao":"REVOGAR"}`; o servidor registra a versão efetivamente revogada. |

Criação de pedido não aceita `clienteId`, preço ou perfil enviados pelo consumidor. A associação do titular vem da autenticação. O pedido retorna `clienteId` opcional ao titular. Operações idempotentes exigem `Idempotency-Key` de 1–128 caracteres visíveis, sem informações pessoais. Repetir a chave para a mesma operação e conteúdo preserva o resultado terminal, inclusive o status de resposta. Depois de 503 ou 504, repetir a mesma chave. Após uma recusa consumada, a próxima tentativa utiliza outra chave. O ajuste manual segue a mesma regra de idempotência da criação para evitar saída duplicada.

## Exemplos de respostas

| Nome | JSON ilustrativo |
| --- | --- |
| `Conta` | `{"id":"{{clienteId}}","perfil":"CLIENTE"}` |
| `Token` | `{"accessToken":"token-sintetico","tokenType":"Bearer","expiresIn":1800}` |
| `Perfil` | `{"id":"{{clienteId}}","perfil":"CLIENTE","unidadeId":null}` |
| `Unidade` | `{"id":"{{unidadeId}}","nome":"Recife Centro","regiao":"PE","ativo":true}` |
| `Produto` | `{"id":"{{produtoId}}","sku":"TAPIOCA-COALHO","nome":"Tapioca de queijo coalho","ativo":true}` |
| `Oferta` | `{"produtoId":"{{produtoId}}","nome":"Cuscuz de demonstração","preco":"12.90","disponivel":true}` |
| `Saldo` | `{"produtoId":"{{produtoId}}","saldoFisico":20,"reservado":4,"disponivel":16}` |
| `Movimento` | `{"id":"{{movimentoId}}","produtoId":"{{produtoId}}","pedidoId":"{{pedidoId}}","tipo":"SALE","quantidade":2,"motivo":"PAGAMENTO_APROVADO","ocorreuEm":"2026-01-01T12:00:00Z"}`. Ajuste manual retorna `ENTRADA` ou `SAIDA`, `pedidoId:null` e `disponivel` após o ajuste. |
| `Pedido` | `{"id":"{{pedidoId}}","unidadeId":"{{unidadeId}}","clienteId":"{{clienteId}}","canalPedido":"APP","status":"AGUARDANDO_PAGAMENTO","total":"25.80","itens":[{"produtoId":"{{produtoId}}","quantidade":2,"precoUnitario":"12.90"}],"createdAt":"2026-01-01T12:00:00Z","expiraEm":"2026-01-01T12:10:00Z"}`. O campo `clienteId` aparece apenas na projeção do titular. Pedidos anônimos e projeções operacionais o omitem. |
| `PedidoCozinha` | `{"id":"{{pedidoId}}","unidadeId":"{{unidadeId}}","canalPedido":"APP","status":"EM_PREPARO","itens":[{"produtoId":"{{produtoId}}","quantidade":2}]}` |
| `Pagamento` aprovado | `{"id":"{{tentativaId}}","pedidoId":"{{pedidoId}}","numeroTentativa":1,"resultado":"APROVADO","statusPedido":"PAGAMENTO_APROVADO","podeTentarNovamente":false}` |
| `Pagamento` primeira recusa no prazo | `{"id":"{{tentativaId}}","pedidoId":"{{pedidoId}}","numeroTentativa":1,"resultado":"RECUSADO","statusPedido":"AGUARDANDO_PAGAMENTO","podeTentarNovamente":true}`. A segunda recusa retorna `CANCELADO` e `false`. |
| `CancelamentoRegistrado` | `{"pedidoId":"{{pedidoId}}","status":"CANCELADO","motivo":"DESISTENCIA"}` |
| `TransicaoRegistrada` | `{"de":"PRONTO","para":"ENTREGUE","motivo":"OPERACAO_UNIDADE","ocorreuEm":"2026-01-01T12:00:00Z"}` |
| `Consentimento` | `{"id":"{{eventoId}}","finalidade":"FIDELIZACAO","versaoAviso":"2026-01","decisao":"CONCEDER","ocorreuEm":"2026-01-01T12:00:00Z"}` |
| Estado do consentimento | `{"finalidade":"FIDELIZACAO","estado":"SEM_REGISTRO","versaoVigente":"2026-01","aviso":"...","ultimoEvento":null}`. Outros estados: `ATIVO`, `REVOGADO` e `DESATUALIZADO`. |
| Saldo | `{"saldo":12,"participante":true,"custoResgate":10,"beneficio":"BENEFICIO_DEMONSTRATIVO"}` |
| Resgate | `{"id":"{{lancamentoId}}","tipo":"RESGATE","pontos":-10,"pedidoId":null,"beneficio":"BENEFICIO_DEMONSTRATIVO","ocorreuEm":"2026-01-01T12:00:00Z","saldoAposResgate":2}` |
| Histórico de pontos · item | `{"id":"{{lancamentoId}}","tipo":"CREDITO","pontos":12,"pedidoId":"{{pedidoId}}","beneficio":null,"ocorreuEm":"2026-01-01T12:00:00Z"}` |
| `Evento` | `{"id":"{{eventoId}}","unidadeId":"{{unidadeId}}","recursoId":"{{pedidoId}}","tipoRecurso":"PEDIDO","acao":"CRIAR_PEDIDO","resultado":"SUCESSO","requestId":"{{requestId}}","ocorreuEm":"2026-01-01T12:00:00Z"}` |
| Página vazia | `{"items":[],"page":1,"limit":20,"total":0}` |

## Erro padronizado

```json
{
  "error": "CAMPO_INVALIDO",
  "message": "Verifique os campos informados.",
  "details": [{"field": "canalPedido", "issue": "Valor ausente ou inválido."}],
  "timestamp": "2026-01-01T12:00:00Z",
  "path": "/api/v1/pedidos",
  "requestId": "00000000-0000-4000-8000-000000000001"
}
```

| HTTP | Códigos previstos |
| --- | --- |
| 401 | `NAO_AUTENTICADO`, `CREDENCIAIS_INVALIDAS` |
| 403 | `SEM_PERMISSAO`, `CANAL_NAO_PERMITIDO`, `CONSENTIMENTO_NECESSARIO` |
| 404 | `RECURSO_NAO_ENCONTRADO` |
| 409 | `ESTOQUE_INSUFICIENTE`, `LIMITE_DE_ESTOQUE`, `OFERTA_INDISPONIVEL`, `TRANSICAO_INVALIDA`, `RESERVA_EXPIRADA`, `CHAVE_JA_UTILIZADA`, `OPERACAO_EM_ANDAMENTO`, `CONTA_INDISPONIVEL`, `SKU_JA_CADASTRADO`, `CONSENTIMENTO_EM_CONFLITO`, `PONTOS_INSUFICIENTES` |
| 422 | `CAMPO_INVALIDO`, `VALOR_FORA_DO_LIMITE`, `PERIODO_INVALIDO`, `FILTROS_INCOMPATIVEIS` |
| 500 | `ERRO_INTERNO` |
| 503 | `BANCO_INDISPONIVEL`, `GATEWAY_INDISPONIVEL` |
| 504 | `TEMPO_LIMITE_GATEWAY` |

As respostas de validação omitem os valores de entrada em `details`. O erro inclui `requestId` correlacionado ao log HTTP. A API versionada envia `Cache-Control: no-store`. O resgate de pontos emite recibo de benefício demonstrativo sem desconto no pedido. Campanhas permanecem no recorte conceitual. Veja as [definições e filtros dos indicadores](indicadores.md) e as [regras de consentimento e pontos](privacidade-fidelizacao.md).
