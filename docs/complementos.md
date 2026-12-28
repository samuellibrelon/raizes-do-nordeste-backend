# Complementos verificados

| Entrega | Evidência de funcionamento |
| --- | --- |
| Consentimento aplicável | Um cliente consultou o aviso, concedeu e revogou a adesão via HTTP. A leitura de histórico permaneceu disponível ao próprio titular. Uma nova tentativa de resgate após revogação retornou 403. O Pytest verificou a versão desatualizada, a revogação antes da entrega e o isolamento de titular e perfil. |
| Fidelização demonstrativa | A entrega de um pedido de R$ 12,90 creditou 12 pontos no padrão. Resgatar custou 10 pontos e repetição com a mesma chave preservou o recibo e o saldo 2. A suíte verificou crédito único, nenhum crédito em pedido anônimo ou cancelado, saldo insuficiente e dois resgates concorrentes com saldo para um. |
| Indicadores | O fixture controlado de Recife distinguiu pedidos criados, entregas e tentativas. Cinco entregas somaram R$ 200,00, com ticket de R$ 40,00. As duas tentativas comerciais do período resultaram em uma aprovação e uma recusa. As falhas de transporte foram conferidas em consulta por ocorrência. Newman também validou acesso da matriz, bloqueios para gerência e estoque da unidade. |
| Persistência | A migration `0003_loyalty` cria os históricos de consentimento e de pontos com vínculos ao titular. `0004_indicators` adiciona índices de consulta e a unicidade da entrega terminal. As migrations foram aplicadas ao PostgreSQL 17.12 e `alembic check` não encontrou novas operações. O ciclo de atualização, retorno a `0002_commerce` e nova atualização passou em esquema isolado. |
| Promoções e campanhas | A [modelagem conceitual](privacidade-fidelizacao.md#promoções-e-campanhas--evolução-conceitual) documenta pontos de integração e limites. Nenhum motor de promoções foi incluído. |

## Execuções registradas

- **Pytest.** A rodada de integração dos complementos aprovou 58 testes em esquemas isolados no PostgreSQL, incluindo a regressão do núcleo.
- **Uvicorn e Newman.** A [coleção](../postman/raizes-do-nordeste.postman_collection.json) executou 73 requisições e 148 verificações sem falhas nessa rodada.
- **Contratos.** O [OpenAPI](openapi.json) tem 27 caminhos e 32 operações. A [matriz de rastreabilidade](rastreabilidade.md) relaciona requisitos e testes.

A política de retenção com rotinas automatizadas segue como evolução. As consultas foram avaliadas com dados sintéticos. A [regressão mais recente](evidencias-finais.md) inclui os complementos.
