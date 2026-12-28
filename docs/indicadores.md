# Indicadores operacionais

## Uso e recortes

Matriz e gerência podem acompanhar volume, vendas e cancelamentos. Canais, status, tentativas e estoque ajudam a investigar diferenças operacionais. As três medidas principais são pedidos criados, valor de vendas concluídas e taxa de cancelamento do grupo de pedidos criados. As demais são diagnósticos ou alertas operacionais. O projeto não define metas porque a base de demonstração é sintética.

O endpoint `GET /api/v1/indicadores/operacao` aceita `inicio` e `fim` com fuso explícito, em janela de até 366 dias, mais `canalPedido`, `unidadeId` e `escopo` opcionais. O intervalo é `[início, fim)`, normalizado para UTC. Os filtros de unidade e canal seguem o pedido de origem em todas as medidas. `ADMIN_MATRIZ` obtém visão de rede por padrão ou seleciona uma unidade. `GERENTE` consulta a própria unidade, recebe 403 em `escopo=REDE` e 404 ao escolher outra unidade. Demais perfis recebem 403.

| Indicador e uso | Definição, fórmula e fonte |
| --- | --- |
| Pedidos para dimensionar demanda | `COUNT(orders.id)` pela criação no período, todos os estados. |
| Vendas concluídas para acompanhar realização | Contagem de pedidos com evento `ENTREGUE` em `order_status_history.occurred_at` no período. Um evento terminal de entrega é garantido por índice único parcial. |
| Valor de vendas concluídas para consolidar faturamento simulado | Soma de `orders.total` das entregas no período, sem multiplicar por itens ou pagamentos. |
| Ticket médio para avaliar valor por venda | Total de vendas concluídas dividido pela contagem de entregas no período. `null` quando não há venda. |
| Produtos mais vendidos para rever mix | Até 10, pela soma de `order_items.quantity` das entregas no período, com valor `SUM(quantity × unit_price)` preservando preço histórico. Empates por ID. O nome retornado vem do cadastro atual. |
| Pedidos e participação por canal para dimensionar atendimento | Contagem do grupo criado no período por `canalPedido`. Participação = pedidos do canal ÷ pedidos do recorte × 100. Com filtro de canal, o denominador contém esse canal. Sem pedidos, participação `null`. |
| Vendas por canal para comparar realização | Contagem e soma monetária dos pedidos entregues no período por canal de origem. |
| Pedidos por status para acompanhar a operação | Contagem por status **atual** dos pedidos criados no período. Pode mudar depois do encerramento da janela. |
| Cancelamento para investigar perdas do grupo | Pedidos desse grupo com estado atual `CANCELADO` ÷ pedidos criados × 100. `null` quando o grupo é vazio. Não mede eventos de cancelamento ocorridos no intervalo. |
| Tempo médio para investigar atrasos | Média em segundos de `entrega.occurred_at − orders.created_at` para entregas no período e duração não negativa. Retorna tamanho da amostra e `null` com menos de cinco durações. |
| Tentativas, aprovações e recusas para acompanhar o gateway | Uma linha por `payment_attempts.id` iniciada no período (`started_at`). Contagens no estado atual da tentativa. Reenvio idempotente não cria outra tentativa. |
| Taxa de recusa comercial | `DECLINED ÷ (APPROVED + DECLINED) × 100` sobre as tentativas iniciadas no período. Pendente, falha técnica e não processada ficam fora do denominador. Sem decisões comerciais, `null`. |
| Ocorrências técnicas para investigar a integração | Contagem de `payment_events` com `TIMEOUT` ou `INDISPONIVEL` ocorridos no período. São eventos de transporte, inclusive de tentativas anteriores à janela. Uma tentativa pode gerar mais de um evento. |

Pedidos criados e vendas entregues usam datas diferentes. Uma entrega no período pode vir de pedido anterior ao início. Por isso, vendas concluídas e pedidos criados não formam uma taxa de conversão diretamente. Valores em BRL e percentuais retornam strings decimais com duas casas. Contagens vazias retornam zero.

## Posição de estoque

`GET /api/v1/indicadores/estoque` retorna o instante do snapshot e usa as mesmas permissões de rede e unidade. Aceita também `produtoId`, `limiar`, `situacao`, `page` e `limit`. O saldo é atual e dispensa filtros de data e canal.

| Indicador e uso | Definição, fórmula e fonte |
| --- | --- |
| Disponível e reservado para planejar reposição | Soma por oferta local de `stock_balances.on_hand`, `reserved` e `on_hand − reserved`, incluindo saldos de ofertas inativas para inventário. |
| Ofertas indisponíveis para investigar indisponibilidade | Contagem no grão unidade × produto com saldo disponível zero ou unidade, produto ou oferta inativos. Usa `stock_balances`, `offers`, `products` e `units`. |
| Ofertas críticas para repor antes de perder venda | Componentes ativos e `0 < disponível ≤ limiar`. `STOCK_LOW_THRESHOLD` define o padrão de cinco. `limiar` pode substituir o padrão nesta consulta. |
| Histórico para explicar variações | `GET /api/v1/unidades/{unidadeId}/estoques/movimentacoes`, no grão de um evento de estoque, filtrável por `produtoId` e com paginação. Usa `stock_movements` sem somar eventos como vendas. |

O filtro `situacao` restringe a lista e seu `total`. O resumo mantém a população de unidade e produto selecionada, permitindo comparar críticos e indisponíveis. No consolidado, o mesmo SKU oferecido em duas unidades conta como duas ofertas. Nenhuma resposta inclui titular, login ou identificador de pagamento.

## Implementação e validação

As agregações rodam em SQL no PostgreSQL, em transação de leitura `REPEATABLE READ`, com uma janela consistente por resposta. Pedidos, entregas, tentativas e eventos técnicos são agregados em suas granularidades antes da montagem do JSON. Os [índices da migration](../migrations/versions/0004_indicators_indexa_recortes_operacionais.py) cobrem criação por data e unidade, entrega terminal, início de tentativa e janela de eventos técnicos. O índice único parcial de entrega protege a contagem de vendas. A base sintética serve ao teste de fórmulas, escopo e limites de período. Não representa carga de produção.

Na base sintética local, `EXPLAIN` escolheu varreduras sequenciais nas consultas diagnósticas por criação, entrega e evento técnico. Os índices foram definidos para favorecer a seletividade de recortes em volumes maiores, cujo efeito precisa ser medido com dados representativos.

O [código das consultas](../src/raizes/infrastructure/operational_reports.py) e os [testes com dados sintéticos](../tests/test_complement_postgres.py) permitem inspecionar as populações e repetir os cálculos. Relatórios de estoque histórico, comparação entre períodos e metas permanecem evoluções possíveis quando houver dados representativos.
