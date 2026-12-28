# Matriz de permissões e privacidade

`U` indica a unidade do principal. `P` indica o próprio titular. `T` indica pedido anônimo do próprio terminal na unidade. `G` indica escopo global. `—` indica operação vedada. Uma identidade técnica de totem não recebe perfil humano.

| Recurso e operação | Público | Cliente | Atendente | Cozinha | Gerente | Admin matriz | Totem |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Login de principal provisionado | Sim | Sim | Sim | Sim | Sim | Sim | Sim |
| Cadastro de conta de cliente | Sim | — | — | — | — | — | — |
| Consultar o próprio perfil humano | — | P | Próprio | Próprio | Próprio | Próprio | — |
| Consultar unidades ativas e cardápio | Sim | Sim | Sim | Sim | Sim | Sim | Sim |
| Cadastrar e editar unidades e catálogo global | — | — | — | — | — | G | — |
| Configurar oferta e preço local | — | — | — | — | U | G | — |
| Criar pedido | — | P · APP/WEB/PICKUP | U · BALCAO anônimo | — | — | — | T · TOTEM anônimo |
| Listar pedidos com filtros | — | P | U | U, só preparo | U | G | — |
| Consultar pedido | — | P | U | U, só preparo | U | G | T |
| Solicitar pagamento mock | — | P | U, pedidos anônimos de balcão | — | — | — | T |
| Iniciar ou concluir preparo | — | — | — | U | — | — | — |
| Confirmar entrega ou retirada | — | — | U | — | — | — | — |
| Cancelar pedido elegível | — | P | — | — | U | G | — |
| Consultar saldo detalhado e movimentos | — | — | — | — | U | G | — |
| Registrar ajuste de estoque | — | — | — | — | U | G | — |
| Consultar e alterar consentimento | — | P | — | — | — | — | — |
| Consultar saldo e histórico de pontos | — | P | — | — | — | — | — |
| Resgatar benefício com adesão válida | — | P | — | — | — | — | — |
| Consultar indicadores | — | — | — | — | U | G | — |
| Consultar auditoria operacional | — | — | — | — | U | G | — |

Global descreve cobertura geográfica das operações atribuídas ao administrador. O princípio de menor privilégio mantém criação, pagamento, preparo, entrega e adesão nos papéis designados. O escopo da cozinha abrange `PAGAMENTO_APROVADO`, `EM_PREPARO` e `PRONTO`, sem contato, preços ou pagamentos. A listagem do cliente usa identidade de autenticação, nunca filtros de outro titular. Atendente, cozinha e gerente são vinculados a uma unidade no MVP. Gateway e tarefas internas atuam via casos de uso de aplicação, sem credencial de usuário humano nem callback HTTP público no mock.

As rotas de catálogo, estoque, pedidos, auditoria, fidelização e indicadores aplicam a matriz. O totem obtém token técnico, consulta apenas pedidos do próprio terminal e recebe 403 ao tentar acessar perfil humano ou a listagem de pedidos. A resposta de auditoria expõe unidade, recurso, ação, resultado e correlação. O identificador do autor fica persistido na trilha sem exposição geral no payload. O [inventário de finalidades e retenção](privacidade-fidelizacao.md) detalha o uso de dados pessoais.

Guarda de função negada retorna 403. Uma consulta a um ID fora da unidade, titularidade ou terminal visível retorna 404 para impedir enumeração. Filtros de listagem operam dentro do conjunto autorizado. 401 é reservado para credencial ausente, inválida ou expirada. O servidor deriva o ator e o cliente do principal autenticado. Provisionamento de equipes e terminais é via seed sintético no MVP. Nenhum consumidor pode alterar perfis pelo cadastro público.

## Inventário de dados e finalidade

| Grupo | Dados e finalidade | Enquadramento a validar para eventual uso real |
| --- | --- | --- |
| Conta e pedido identificado | E-mail para login, hash de senha e ID interno para titularidade, operação e acompanhamento | Art. 7º, V, da LGPD quando o tratamento for necessário ao contrato ou etapa preliminar solicitada pelo titular |
| Conta de funcionário | Identificador de login, hash, perfil e unidade para controle de acesso e atribuição de ações | Base depende do vínculo entre operador e controlador e da finalidade concreta. Avaliar os incisos aplicáveis do art. 7º antes de uso real |
| Adesão à fidelidade | Identificador do titular, finalidade, versão do aviso, ação e instante. O titular registra concessão ou revogação | Consentimento para essa finalidade, conforme arts. 7º, I, e 8º. A compra independe da adesão |
| Auditoria operacional | IDs internos de ator, unidade e recurso, ação, resultado, UTC e `requestId` para rastrear operações sensíveis | Avaliar necessidade, finalidade e base específica antes de uso real. A trilha acessível pelo gerente contém somente eventos da sua unidade |

O registro de consentimento é cronológico. O servidor define a versão do aviso vigente, armazena a escolha expressa e audita a operação sem copiar o conteúdo da conta. A versão e a finalidade são mantidas para rastrear concessões e revogações. Nenhum consentimento publicitário vem pré-selecionado. Evite dados como CPF, telefone, endereço, idade, cartão e geolocalização no fluxo inicial.

Logs e respostas excluem senhas, hashes, tokens, cabeçalhos de autenticação, query strings sensíveis e mensagens internas do gateway. A requisição que consulta auditoria é auditada como acesso. Operações com falha são registradas com códigos e identificadores estritamente necessários. O conjunto de testes e a demonstração usam dados sintéticos.

Para uso real, definir prazos por finalidade e hipóteses de conservação dos arts. 15 e 16. Estratégia prevista: separar identificador operacional de dados da conta, limitar o acesso ao histórico e conservar indicadores agregados quando possível. Substituir ou remover um identificador só constitui anonimização se a reidentificação deixar de ser razoavelmente viável. A política de retenção e anonimização permanece em projeto.

Referência legal consultada: [Lei nº 13.709/2018, texto compilado no Planalto](https://planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709compilado.htm).
