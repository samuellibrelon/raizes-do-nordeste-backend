# Privacidade, consentimento e fidelização

## Controle implementado

O cliente consulta o aviso vigente e o estado da finalidade `FIDELIZACAO`. Registra a concessão enviando a versão vigente ou revoga a concessão anterior. O banco preserva a finalidade, a versão, a decisão, o instante e a ordenação dos eventos. Uma mudança de versão torna a concessão anterior desatualizada para novas operações. Revogar preserva a versão da concessão revogada. Ao mudar o texto ou a finalidade, publique outra `LOYALTY_NOTICE_VERSION` e preserve a edição anterior junto ao histórico versionado. A ordem dos eventos é controlada pelo banco no escopo do titular.

O backend verifica o estado vigente antes de creditar pontos na entrega ou resgatar um benefício. Login, compra, pagamento e acompanhamento do pedido continuam disponíveis independentemente da adesão. Saldo e histórico próprios continuam disponíveis após revogação para consulta pelo titular. Créditos e débitos permanecem bloqueados até nova concessão válida.

Somente `CLIENTE` acessa os endpoints de consentimento e fidelização. O titular é derivado da autenticação e nenhuma rota aceita um ID de cliente para trocar de conta. Consultas ao perfil próprio, ao consentimento, ao saldo e ao histórico geram eventos de auditoria. Crédito e resgate também deixam trilha. A API de auditoria apresenta ações, escopo e correlação conforme o papel. Ela omite e-mail, hash, token e o conteúdo do aviso. Os registros por finalidade sem unidade ficam fora do recorte do gerente. Pedidos da cozinha e indicadores omitem identificadores de clientes. Os logs HTTP mantêm o modelo da rota e o `requestId`, sem corpo, URL com parâmetros ou credenciais.

A API versionada envia `Cache-Control: no-store` para reduzir a persistência de respostas em caches.

## Finalidades e bases legais de referência

As bases abaixo orientam a análise do protótipo sintético. A finalidade concreta, os papéis de controlador e operador e a base de cada tratamento precisam ser formalizados pelo controlador antes de uso com dados reais.

| Finalidade | Dados minimizados e referência legal |
| --- | --- |
| Autenticação do cliente e execução do pedido | E-mail para login, hash de senha, ID interno e vínculo com o pedido quando escolhido. Art. 7º, V, quando o dado for necessário à execução do contrato ou de procedimento preliminar a pedido do titular. O fluxo admite pedido anônimo nos canais já aprovados. |
| Contas operacionais de funcionários | Login, hash, perfil e unidade. Avaliar o art. 7º, V, quando houver necessidade ligada ao vínculo contratual. O art. 7º, II depende da identificação de obrigação concreta, quando aplicável. |
| Adesão, crédito e resgate de fidelidade | Identificador interno, finalidade, versão, ação, instante, referência ao pedido elegível e pontos. Consentimento opcional, específico e revogável. Arts. 7º, I, e 8º. |
| Consulta dos dados próprios e prova da escolha | Histórico mínimo para dar acesso ao titular conforme art. 18 e demonstrar a manifestação de vontade conforme art. 8º. Avaliar a conservação desses registros depois do término nos termos dos arts. 15 e 16. A revogação encerra o tratamento futuro baseado naquela autorização. |
| Segurança e investigação de incidentes | IDs internos, horário, ação, escopo e correlação. Os arts. 6º e 46 orientam minimização e segurança. O art. 7º, IX, é uma hipótese a avaliar para dados não sensíveis, com finalidade legítima, necessidade, balanceamento e salvaguardas conforme a ANPD. Se houver obrigação específica, avaliar art. 7º, II. |
| Indicadores de operação | Agregações por unidade, canal, status e produto, sem expor contas individuais. O tratamento da fonte identificável exige base e controle de finalidade próprios. Um agregado só recebe tratamento de anonimizado quando a possibilidade razoável de reidentificação foi avaliada, conforme art. 12. |

Referências primárias consultadas. [Lei nº 13.709/2018, texto atualizado na Câmara dos Deputados](https://www2.camara.leg.br/legin/fed/lei/2018/lei-13709-14-agosto-2018-787077-normaatualizada-pl.html). [ANPD, Guia Orientativo sobre Legítimo Interesse](https://www.gov.br/anpd/pt-br/assuntos/noticias/anpd-lanca-guia-orientativo-sobre-legitimo-interesse).

### Retenção e anonimização propostas

1. Separar dados cadastrais, trilhas técnicas e lançamentos do programa. Definir prazos por finalidade e revisá-los com o controlador. Como referências operacionais para primeiro dimensionamento, avaliar 30 dias para telemetria HTTP e 180 dias para auditoria interna, sujeitos a necessidade, investigação, obrigação e política documentadas. Esses valores são propostas internas.
2. Tratar término de finalidade, revogação e solicitação do titular separadamente. Suspender o uso promocional no momento da revogação. Avaliar a conservação de evidências mínimas e o atendimento a direitos ou obrigações antes de eliminar ou desvincular registros. Auditar ações de retenção e direitos do titular sem replicar seu conteúdo nos logs.
3. Para análise histórica de longo prazo, produzir agregados por unidade e dia sem IDs pessoais. Avaliar granularidade, combinações e grupos pequenos antes de chamar uma saída de anonimizada. Pseudonimização de chave é uma salvaguarda e requer proteção contra associação posterior.
4. Usar apenas dados sintéticos no seed, nos testes e no material de demonstração. A aplicação ainda aguarda rotinas automáticas de expurgo, atendimento completo a solicitações de titulares e análise de risco de reidentificação para uma eventual operação real.

## Regras demonstrativas do programa

- Elegível é o pedido identificado que transita para `ENTREGUE` com cliente ativo e consentimento vigente naquele momento. Pedidos anônimos, cancelados e entregas anteriores à adesão permanecem fora do crédito.
- O cálculo é `floor(total em BRL) × LOYALTY_POINTS_PER_REAL`. O padrão é 1 ponto por real inteiro. Um pedido de R$ 12,90 gera 12 pontos no padrão. Saldo e débitos são inteiros. Pontos têm uso exclusivo no programa e não são convertíveis em dinheiro.
- `BENEFICIO_DEMONSTRATIVO` custa `LOYALTY_REDEMPTION_COST` pontos, com padrão de 10. Um resgate aprovado grava débito e retorna recibo identificável. O resgate é concluído no registro do benefício demonstrativo. Ele não é cupom, desconto ou autorização de brinde físico. Não modifica o total de pedidos nem consome estoque de produtos.
- Cancelamentos anteriores à entrega dispensam estorno de pontos. A entrega terminal já bloqueia cancelamentos tardios no núcleo. Devoluções ou estornos pós-entrega exigirão regra explícita de lançamento compensatório.
- A revogação bloqueia crédito e resgate, preservando saldo e histórico para consulta. Uma nova concessão válida permite usar o saldo preservado sem recalcular pedidos anteriores. O replay de resgate exige consentimento vigente e retorna a resposta original sem novo débito.
- O PostgreSQL mantém um histórico transacional de créditos e débitos, com FKs que vinculam pedido e consentimento ao mesmo titular, e crédito único por pedido. A trava do titular serializa decisão de consentimento, crédito e resgate. A entrega e o crédito são gravados na mesma transação. O resgate verifica saldo e grava o débito junto do registro idempotente. O saldo é a soma dos lançamentos.

Taxa, valor de resgate e efeitos de cancelamento e revogação são decisões do programa demonstrativo. Os [testes de fidelização](complementos.md) cobrem o crédito na entrega e o resgate.

## Promoções e campanhas — evolução conceitual

Uma campanha futura pode ter versão, vigência, escopo de unidades e canais, ofertas elegíveis, regra de cumulatividade e limites de uso. O catálogo informa elegibilidade e preço base. O pedido aplica a regra vigente e grava um snapshot do benefício e do preço no item. Fidelidade pode oferecer um canal adicional de benefícios, com controle de reserva e compensação se um desconto afetar pagamentos. Campanhas com uso de dados pessoais, segmentação ou comunicação exigem avaliação de finalidade e base legal próprias. A adesão à fidelidade não autoriza automaticamente esses tratamentos. Fórmulas comerciais, motor de campanhas e personalização permanecem planejados.
