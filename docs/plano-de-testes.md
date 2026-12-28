# Plano de testes

As linhas `T01–T37` foram exercitadas pela [coleção Postman](../postman/raizes-do-nordeste.postman_collection.json) contra API e PostgreSQL nativos. Use `/api/v1` como prefixo. A coleção encadeia tokens e IDs usando variáveis de execução, com dados sintéticos. Consulte os [resultados finais por cenário](evidencias-finais.md).

| ID · Tipo | Cenário e endpoint | Pré-condição e entrada | Resultado esperado | Requisição na coleção |
| --- | --- | --- | --- | --- |
| T01 · + | Login `POST /auth/login` | Cliente provisionado, senha válida | 200, `accessToken` e `tokenType=Bearer` | Autenticação / T01 Login válido |
| T02 · − | Acesso sem token `GET /pedidos` | Sem cabeçalho bearer | 401, `NAO_AUTENTICADO` | Autenticação / T02 Consultar pedidos sem token |
| T03 · − | Perfil sem permissão `GET /auditorias` | Cliente autenticado | 403, `SEM_PERMISSAO` | Autenticação / T03 Cliente consulta auditoria |
| T04 · − | Canal ausente `POST /pedidos` | Cliente logado, sem `canalPedido` | 422, `details` aponta o campo | Validações / T04 Canal ausente |
| T05 · − | Tipo inválido `POST /pedidos` | Cliente logado, quantidade `"dois"` | 422, `details` aponta quantidade | Validações / T05 Quantidade inválida |
| T06 · + | Criação `POST /pedidos` e conferência `GET /unidades/{unidadeId}/estoques/movimentacoes` | Cliente logado, cuscuz disponível, uma unidade em `APP`; gerente da unidade consulta movimentos pelo produto | 201, `AGUARDANDO_PAGAMENTO` e `canalPedido=APP`; 200 com movimento `RESERVE` para o pedido | Fluxo de aprovação e entrega / T06 Criar pedido APP e reservar, T06.1 Conferir reserva antes do pagamento |
| T07 · − | Produto/unidade inexistente `POST /pedidos` | Token válido e UUID de produto sem cadastro | 404, `RECURSO_NAO_ENCONTRADO` | Validações / T07 Produto ou unidade inexistente |
| T08 · − | Estoque insuficiente `POST /pedidos` | Oferta ativa de suco, saldo zero | 409, `ESTOQUE_INSUFICIENTE` | Validações / T08 Estoque insuficiente |
| T09 · + | Primeira aprovação `POST /pedidos/{pedidoId}/pagamentos` | Pedido pendente, mock aprova, chave nova | 201, `APROVADO`, `PAGAMENTO_APROVADO`, `numeroTentativa=1` | Fluxo de aprovação e entrega / T09 Aprovar na primeira tentativa |
| T10 · − | Primeira recusa `POST /pedidos/{pedidoId}/pagamentos` | Pedido no prazo, mock recusa primeira, chave nova | 201, `RECUSADO`, `AGUARDANDO_PAGAMENTO` | Recusas e repetição / T10 Registrar primeira recusa |
| T11 · + | Segunda aprova `POST /pedidos/{pedidoId}/pagamentos` | Primeira recusa no prazo, chave diferente e mock aprova segunda | 201, `APROVADO`, `numeroTentativa=2` | Recusas e repetição / T11 Aprovar a segunda tentativa |
| T12 · − | Segunda recusa `POST /pedidos/{pedidoId}/pagamentos` | Primeira recusa no prazo, chave diferente e mock recusa segunda | 201, `RECUSADO`, `CANCELADO`, `numeroTentativa=2` | Recusas e repetição / T12 Recusar segunda tentativa e cancelar |
| T13 · + | Rastreio de canal `GET /pedidos?canalPedido=TOTEM` | Gerente local, pedido TOTEM criado nesta execução | 200, somente `TOTEM`, incluindo o pedido novo | Multicanalidade e cancelamento / T13 Filtrar pedidos por canal |
| T14 · + | Preparo e entrega `PATCH /pedidos/{pedidoId}/status` | Pedido aprovado, tokens da cozinha e atendente | 200 em sequência `EM_PREPARO`, `PRONTO`, `ENTREGUE` | Fluxo de aprovação e entrega / T14.1 Iniciar preparo, T14.2 Concluir preparo, T14.3 Entregar |
| T15 · + | Auditoria `GET /auditorias?recursoId={pedidoId}` | Gerente local, criação, pagamento e mudanças executados | 200, ações de criação, pagamento e mudança de status | Fluxo de aprovação e entrega / T15 Consultar auditoria de pedido |
| T16 · − | Canal inválido `POST /pedidos` | Token válido, `canalPedido=SMS` | 422, `CAMPO_INVALIDO` | Validações / T16 Canal inválido |
| T17 · − | Transição inválida `PATCH /pedidos/{pedidoId}/status` | Cozinha local, pedido pago, tentar `PRONTO` direto | 409, `TRANSICAO_INVALIDA` | Fluxo de aprovação e entrega / T17 Cozinha tenta pular etapa |
| T18 · + | Replay `POST /pedidos/{pedidoId}/pagamentos` | Repetir chave de recusa já registrada | Mesmo 201 e ID da tentativa | Recusas e repetição / T18 Repetir a mesma tentativa recusada |
| T19 · − | Timeout e recuperação `POST /pedidos/{pedidoId}/pagamentos` | Mock perde a resposta depois de decidir | 504 `TEMPO_LIMITE_GATEWAY`, seguido de 201 na mesma tentativa | Falhas técnicas / T19.1 Simular perda da resposta do gateway, T19.2 Recuperar decisão na mesma tentativa |
| T20 · + | Pedido anônimo `POST /pedidos` | Totem vinculado, canal `TOTEM` | 201, `AGUARDANDO_PAGAMENTO` e canal persistido | Multicanalidade e cancelamento / T20 Criar pedido anônimo no TOTEM |
| T21 · − | Outra unidade `GET /pedidos/{pedidoId}` | Gerente autenticado, pedido de outra unidade | 404, `RECURSO_NAO_ENCONTRADO` | Fluxo de aprovação e entrega / T21 Consultar pedido de outra unidade |
| T22 · + | Cancelamento no prazo `POST /pedidos/{pedidoId}/cancelamentos` | Titular, pedido pendente sem tentativa aberta | 201, `CANCELADO` | Multicanalidade e cancelamento / T22 Titular cancela antes do pagamento |
| T23 · + | Consentimento `POST` e `GET /usuarios/me/consentimentos` | Cliente, versão vigente, concessão seguida de revogação | 201 nas alterações e 200 na consulta, com versão e ordem corretas | Privacidade e fidelização / T23.1 Conceder consentimento, T23.2 Revogar consentimento, T23.3 Conferir histórico de consentimentos |
| T24 · − | Cancelamento tardio `POST /pedidos/{pedidoId}/cancelamentos` | Pedido entregue, token do titular | 409, `TRANSICAO_INVALIDA` | Fluxo de aprovação e entrega / T24 Bloquear cancelamento após entrega |
| T25 · + | Cardápio local `GET /unidades/{unidadeId}/cardapio` | Recife com cuscuz disponível e suco esgotado | 200, cuscuz a 12.90, indicadores de disponibilidade | Unidades e catálogo / T25 Consultar cardápio de Recife |
| T26 · − | Resgate sem adesão `POST /fidelidade/resgates` | Titular recém-cadastrado, chave e benefício válidos | 403, `CONSENTIMENTO_NECESSARIO` | Privacidade e fidelização / T26 Bloquear resgate sem adesão |
| T27 · + | Entrega elegível `PATCH /pedidos/{pedidoId}/status` e consulta de saldo | Aviso vigente, pedido pronto de R$ 12,90 e atendente local | 200 `ENTREGUE` e 12 pontos em `GET /fidelidade/saldo` | Privacidade e fidelização / T27 Entregar pedido elegível, Consultar saldo creditado na entrega |
| T28 · + | Resgate `POST /fidelidade/resgates` | Saldo 12, custo demonstrativo 10, novo pedido idempotente de resgate | 201, débito de 10 e saldo 2 | Privacidade e fidelização / T28 Resgatar benefício |
| T29 · + | Replay do resgate `POST /fidelidade/resgates` | Repetição de chave e entrada | 201, mesmo recibo e mesmo saldo | Privacidade e fidelização / T29 Repetir resgate com a mesma chave |
| T30 · − | Saldo insuficiente `POST /fidelidade/resgates` | Saldo 2, nova chave, benefício de 10 | 409, `PONTOS_INSUFICIENTES` | Privacidade e fidelização / T30 Bloquear novo resgate sem saldo |
| T31 · + | Histórico `GET /fidelidade/movimentacoes` | Crédito e resgate registrados | 200, um resgate e um crédito no histórico próprio | Privacidade e fidelização / T31 Conferir histórico de pontos |
| T32 · − | Resgate após revogação `POST /fidelidade/resgates` | Consentimento revogado e chave anterior | 403, `CONSENTIMENTO_NECESSARIO` | Privacidade e fidelização / T32 Revogação bloqueia inclusive replay de resgate |
| T33 · + | Operação por canal `GET /indicadores/operacao` | Gerente, período com pedidos e `canalPedido=APP` | 200, escopo da própria unidade e subtotal por status consistente | Indicadores operacionais / T33 Consultar operação da unidade por período e canal |
| T34 · + | Operação de rede `GET /indicadores/operacao` | Administrador, intervalo válido e `escopo=REDE` | 200, visão consolidada com entregas e tentativas | Indicadores operacionais / T34 Matriz consulta a rede |
| T35 · − | Rede para gerente `GET /indicadores/operacao` | Gerente envia `escopo=REDE` | 403, `SEM_PERMISSAO` | Indicadores operacionais / T35 Gerente tenta consultar a rede |
| T36 · − | Outra unidade `GET /indicadores/operacao` | Gerente de Recife envia ID de Caruaru | 404, `RECURSO_NAO_ENCONTRADO` | Indicadores operacionais / T36 Gerente tenta consultar outra unidade |
| T37 · + | Estoque indisponível `GET /indicadores/estoque` | Gerente, seed aplicado e `situacao=INDISPONIVEL` | 200, saldo físico menos reservado coincide com disponível e lista filtrada | Indicadores operacionais / T37 Consultar estoque indisponível da unidade |

Casos adicionais executados no Pytest com banco real:

- **IT-01.** Duas criações simultâneas para a última unidade de estoque. Uma reserva vence e a outra obtém 409, sem saldo negativo ou gravação parcial.
- **IT-02.** Validar duração configurada, vencimento persistido e liberação única. Simular falha antes da decisão e avançar até `reconcile_by`. Confirmar `NOT_PROCESSED`, cancelamento, liberação e rejeição de aprovação tardia. Simular perda da resposta após decisão aprovada e verificar confirmação e baixa única, inclusive após expirar a reserva.
- **IT-03.** Disputar replay, cancelamento e finalização. Confirmar que apenas uma decisão compatível com o estado vence e nenhuma baixa ou liberação se duplica.
- **IT-04.** Reiniciar o adaptador mock entre envio e finalização. Reutilizar referência, recuperar decisão e verificar correlação de tentativa, histórico, estoque e auditoria.
- **IT-05.** Validar migrations em PostgreSQL vazio, impedir registros fora das restrições e comparar esquema efetivo com o DER.
- **IT-06.** Inspecionar respostas e logs de login, operação e falhas. Confirmar ausência de senha, hash, token e dados pessoais dispensáveis. Confirmar registro do acesso à auditoria.
- **IT-07.** Validar versão vigente, histórico próprio, acesso por papel, auditoria, nova versão e revogação antes da entrega. Verificar ausência de crédito após revogação, em pedido anônimo e após cancelamento.
- **IT-08.** Reexecutar o crédito da mesma entrega, conferir restrição de unicidade e disputar dois resgates com saldo para um único. Validar saldo e histórico depois do resultado.
- **IT-09.** Usar casos sintéticos com valores conhecidos, criações antes e no início do período, evento na borda exclusiva e duas tentativas no mesmo pedido. Verificar quantidades, somas, taxas, denominadores vazios, média de processamento, filtros, estoque e isolamento entre unidades.
