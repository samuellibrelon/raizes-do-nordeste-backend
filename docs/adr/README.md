# Registros de decisões arquiteturais

## ADR-001 — Monólito modular e persistência relacional

**Situação** — Aprovada. Camadas API, Application, Domain e Infrastructure. Python 3.13, FastAPI, Pydantic, SQLAlchemy síncrono, Alembic, PostgreSQL 17, Psycopg, Pytest e Postman. Compose inicia o banco local. A configuração e a migração serão testadas em PostgreSQL.

**Alternativas** — Acesso assíncrono introduziria mais estados de execução à integração com o banco. SQLite reduz o custo de instalação, mas o teste da trava de linha e das restrições concorrentes precisa usar PostgreSQL. Separar APIs em serviços acrescentaria coordenação distribuída ao fluxo que já compartilha invariantes de pedido e estoque.

**Efeito** — API delega para aplicação, que aplica regras de domínio e depende de portas para persistência e pagamento. Infraestrutura fornece os adaptadores. A aplicação usa uma unidade de trabalho SQL por operação e interfaces somente onde há uma fronteira real. Antes da entrega, as versões resolvidas das dependências deverão ser fixadas para permitir reproduzir a validação.

## ADR-002 — Reserva local e expiração

**Situação** — Reserva na criação, baixa na aprovação e liberação definitiva aprovadas. **10 minutos** são o padrão aprovado no projeto para `STOCK_RESERVATION_MINUTES`. É uma política configurável da aplicação. Na criação, o prazo calculado fica gravado no pedido, de forma que uma alteração posterior só afete novos pedidos. O relógio UTC é injetável nos testes.

**Alternativas** — Baixar na criação exigiria devolver estoque em todas as falhas. Baixar apenas na aprovação sem reservar permitiria cobrar por um item esgotado. Renovar a cada chamada permitiria retenção indefinida por repetição.

**Efeito** — Travas de linha, restrições SQL e transações atômicas. Pedidos sem pagamento em aberto podem expirar. Se houver resultado incerto, a reserva aguarda resolução da tentativa existente. Uma varredura em lotes resolve reservas vencidas, com aplicação da regra de prazo também ao solicitar pagamento. Ver [regras](../regras-de-negocio.md#reserva-e-expiração).

## ADR-003 — Gateway mock, duas decisões e idempotência

**Situação** — Número de decisões comerciais aprovado. A tentativa é persistida antes do envio e possui referência estável. O mock é determinístico e recebe somente referência, valor e dados sintéticos de controle do cenário de teste.

**Alternativas** — Uma chamada externa dentro da transação manteria travas abertas. Contar timeout como recusa confundiria falha técnica com decisão do provedor. Criar uma tentativa nova após resposta incerta pode duplicar pagamentos.

**Efeito** — Uma tentativa aberta por pedido, replay com a mesma chave e finalização atômica com a saída de estoque. O mock terá um registro durável por referência, em transação própria. Uma consulta devolve a decisão já registrada. O encerramento atômico de uma referência sem decisão grava `NOT_PROCESSED` e impede uma aprovação posterior. A reconciliação usa esse encerramento ao alcançar o prazo gravado da reserva mais uma janela configurável de **120 segundos** (`PAYMENT_RECONCILIATION_GRACE_SECONDS`, padrão do projeto). O reconciliador poderá reaplicar o resultado até confirmar a transação do pedido. Provedor real, estorno e captura financeira exigiriam contrato próprio. Ver [regras](../regras-de-negocio.md#reconciliação-de-pagamento-incerto) e [sequência](../diagramas/sequencia.md).

## ADR-004 — Identidade, canal e autorização

**Situação** — Cinco perfis humanos aprovados, com escopo por unidade e anonimato em balcão e totem. JWT de curta duração e armazenamento de senhas com Argon2id usando biblioteca estabelecida. Uma identidade técnica vinculada à unidade autentica o totem pelo mesmo ponto de entrada, com credencial provisionada somente para desenvolvimento e sem papel humano.

**Alternativas** — Um totem público sem identidade impediria limitar a unidade e identificar o terminal. Um perfil de atendente compartilhado concederia acesso a operações desnecessárias. Aceitar `clienteId` escolhido pelo chamador permitiria atribuição indevida.

**Efeito** — O servidor deriva o titular da sessão e controla combinações de ator e canal. JWT identifica o principal. O escopo e a ativação corrente são verificados no servidor. Tokens e segredos ficam fora dos logs. Ver [matriz](../permissoes.md).

## ADR-005 — Corte do MVP e histórico de variantes

**Situação** — Fluxo A aprovado. Catálogo global com oferta por unidade e representação de variante regional como SKU distinto. O MVP ativa ou desativa a oferta por unidade e preserva o preço no item do pedido.

**Alternativas** — Um único saldo global não distingue disponibilidades. Estoque por receita e calendário sazonal automatizado exigem composição, planejamento e regras comerciais próprias.

**Efeito** — Saldo por SKU vendável, sem ficha técnica de insumos. Fidelidade, promoções e relatórios abrangentes têm extensão conceitual própria. Mantêm-se diagramas de execução coerentes com as tabelas e rotas do MVP.

## ADR-006 — Travas, fronteiras SQL e retentativas no núcleo

**Situação** — Implementado e coberto por testes em PostgreSQL. A porta de pagamento permanece explícita. A camada de aplicação recebe um repositório SQLAlchemy com consultas e locks, usando os registros tipados do adaptador para evitar duplicação de mapeamento. O domínio concentra enums e regras de autorização por canal, saldo e transição, sem depender da API ou do banco.

**Alternativas** — Atualizar saldo sem trava permitiria que dois pedidos lessem a mesma disponibilidade. Usar apenas isolamento serializável exigiria tratar reexecução global de transações. Um lock exclusivo na unidade inteira serializaria vendas de produtos independentes.

**Efeito** — A criação trava unidade, produtos e ofertas em leitura consistente e bloqueia os saldos selecionados em ordem de UUID com `FOR UPDATE`. Movimentos manuais bloqueiam o mesmo saldo. A finalização bloqueia o pedido e os saldos dos itens na mesma ordem. Checks e índices únicos protegem invariantes de saldo, tentativa aberta, aprovação e movimento. A chave de idempotência tem escopo por ator e operação e associa uma impressão digital da entrada normalizada. O simulador dá sua decisão em uma transação independente, com `INSERT ON CONFLICT DO NOTHING` por referência. A varredura em lotes do próprio processo é suficiente para a demonstração local. Operação com metas de recuperação e disponibilidade definidas exigirá monitoramento e estratégia de execução do reconciliador.

## ADR-007 — Adesão explícita e ledger de fidelidade

**Contexto.** A compra continua disponível sem adesão a tratamentos opcionais. Crédito, revogação e resgate podem disputar o mesmo titular.

**Decisão.** Adotar eventos versionados de consentimento e ledger de pontos. Concessão, revogação, crédito e resgate serializam no registro do titular. Entrega e crédito compartilham a transação do pedido. O crédito é único por pedido e o resgate guarda sua resposta com a chave idempotente. O benefício demonstrativo é independente dos preços pedidos e de pagamentos.

**Alternativas e efeitos.** Guardar somente o estado atual perderia a origem da decisão. Manter um contador de saldo separado adicionaria uma segunda fonte de verdade no volume inicial. Um desconto imediato exigiria reserva, estorno e cálculo financeiro adicional. A soma do ledger atende ao recorte atual. Revogar congela novos lançamentos de uso e preserva leitura pelo titular. Um futuro volume elevado poderá justificar uma projeção de saldo reconciliável.

## ADR-008 — Agregações operacionais no PostgreSQL

**Contexto.** Visões de rede e unidade precisam ler pedidos, entregas, tentativas, falhas e ofertas sem cruzar granularidades.

**Decisão.** Usar SQL na base transacional, com filtros autorizados e snapshot somente leitura. Pedidos são contabilizados pela criação, vendas pela entrega e tentativas pelo início. Falhas são eventos técnicos pela ocorrência. Índices apoiam as datas e unidades usadas nas consultas. Estoque é uma fotografia das ofertas por unidade.

**Alternativas e efeitos.** Agregar um único join entre itens e tentativas duplicaria fatos. Um pipeline ou warehouse acrescentaria estado e latência de atualização desnecessários para os dados disponíveis. O backend devolve medidas rastreáveis e explicita populações, amostras e limites. Consultas repetidas de alto volume precisam de medição antes de decidir por projeções ou réplicas.
