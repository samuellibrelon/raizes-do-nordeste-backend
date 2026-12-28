# Fluxo crítico implementado

O núcleo foi validado em PostgreSQL 17.12, com dados sintéticos e FastAPI executada localmente em Uvicorn. A [coleção Postman](../postman/raizes-do-nordeste.postman_collection.json) percorre o cardápio, criação e reserva, pagamento, baixa de estoque, preparo, pedido pronto e entrega. Também cobre recusas, cancelamento, erros de escopo e retomada de falhas técnicas.

## Entregas e evidência

| Componente | Implementação e verificação |
| --- | --- |
| Unidades e catálogo | Criação e edição administrativas, região, ativação, SKU, oferta e preço por unidade. A coleção consultou Recife; o Pytest comparou ofertas e preços de Recife e Caruaru e verificou a proibição de editar outra unidade. |
| Estoque | Saldo físico e reservado, movimentos de entrada/saída, reserva, liberação e venda. O Pytest disputou a última unidade entre dois pedidos e confirmou uma reserva e uma resposta 409. A coleção verificou exatamente uma baixa no aprovado e liberação sem baixa na segunda recusa. |
| Pedidos | `canalPedido` validado e persistido, autoria e titularidade, preço histórico, filtros, preparo, entrega, cancelamento e histórico. A coleção observou as transições `EM_PREPARO`, `PRONTO` e `ENTREGUE`. O Pytest verificou que editar o preço altera pedidos novos, preservando pedidos gravados. |
| Gateway mock | Aprovação direta, recusa seguida de aprovação e duas recusas validadas via HTTP. Os casos 503 e 504 mantiveram a tentativa original. O Pytest verificou replay concorrente com uma única baixa e reconciliação de decisão perdida. |
| Expiração | Varredura executada pela aplicação e também testada com relógio controlado. Uma referência sem decisão foi selada como `NOT_PROCESSED`, cancelando o pedido e liberando o saldo. Uma tentativa de aprovação tardia encontrou o resultado terminal e deixou o saldo preservado. |
| Segurança operacional | JWT e regras de papel, titular, unidade e totem verificadas. A projeção da cozinha omite valores. A auditoria registra criação, status, cancelamento, reserva, baixa, liberação, ajustes, pagamento e consulta da trilha. Respostas e logs evitam expor credenciais. |
| Migrations | `0001_foundation` para unidades e identidades. `0002_commerce` para catálogo, estoque, reservas, movimentos, pedidos, itens, histórico, auditoria, tentativas, eventos de pagamento, decisões duráveis e idempotência. A suíte aplica migrations a esquemas PostgreSQL isolados, e o Alembic verificou o alinhamento com os modelos. |

## Resultados executados

Resultados históricos da etapa do núcleo. A [revisão final](evidencias-finais.md) reúne as evidências atuais.

- Newman 6.2.1 executou **48 requisições e 98 verificações, com zero falhas**, em Uvicorn com PostgreSQL nativo.
- Na etapa do núcleo, o Swagger/OpenAPI confirmou 20 caminhos e 24 operações. A [especificação atual](openapi.json) inclui também os módulos complementares.
- A coleção comprova criação `201`, primeira recusa sem cancelamento, aprovação na segunda tentativa, segunda recusa com `CANCELADO`, replay da mesma tentativa, erro 409 para estoque e transição, 401 sem token, 403 sem papel e 404 fora do escopo.
- Pytest concluiu **47 testes aprovados**, incluindo regras de canal, rollback, concorrência, idempotência, escopo, prazo e reconciliação automática. A suíte isolou as tabelas em esquemas de teste. O adaptador de testes da Starlette emitiu um aviso de depreciação.

## Limites do recorte

O reconciliador reside no processo da API. Durante indisponibilidade do PostgreSQL, decisões e liberações esperam a recuperação do banco. Os índices e a idempotência permitem retomar as pendências. O gateway é local e compartilha a instância PostgreSQL com o monólito, embora grave suas decisões em transação independente. As regras de timeout, número de tentativas, idempotência, travas e selamento são decisões de engenharia do projeto.

Os [testes de consentimento, fidelização e indicadores](complementos.md) exercitam esses módulos sobre o mesmo fluxo. Campanhas, estornos, devoluções e rotinas de retenção e anonimização permanecem como evolução.
