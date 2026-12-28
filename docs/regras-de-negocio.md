# Regras de negócio do MVP

## Canal e valor

- **RN-01.** O pedido pertence a uma unidade e a um canal imutável. Valores de `canalPedido` são `APP`, `TOTEM`, `BALCAO`, `PICKUP` e `WEB`. Clientes autenticados originam `APP`, `WEB` ou `PICKUP`. Atendentes originam `BALCAO` e dispositivos da unidade originam `TOTEM`. Balcão e totem admitem pedido sem titular. No MVP, o cliente autenticado cria via canal próprio. Associação posterior de pedidos de balcão ou totem exigirá um fluxo de vinculação verificável.
- **RN-02.** Pedido tem pelo menos um item. Quantidade é inteira positiva e cada produto aparece uma vez. Unidade ativa, oferta ativa e saldo suficiente são revalidados durante a reserva. Ausência de unidade ou produto retorna 404. Oferta indisponível ou saldo insuficiente retorna 409.
- **RN-03.** A aplicação usa `Decimal` com duas casas e PostgreSQL `NUMERIC`, em BRL. Preço do item vem da oferta da unidade e é gravado no pedido. O cliente fornece IDs e quantidades, e o servidor calcula total e subtotais.

O administrador gerencia unidades e SKUs globais. Gerentes editam ofertas apenas na própria unidade. A desativação de unidade, produto ou oferta bloqueia a criação de novos pedidos dependentes e preserva o histórico e o andamento dos pedidos existentes. O cardápio público exibe preços locais e um indicador de disponibilidade, sem expor o saldo operacional.

## Reserva e expiração

- **RN-04.** Na criação, a operação trava saldos por unidade e produto em ordem estável. Depois de validar todos os itens, grava pedido, itens, reserva por item e eventos na mesma transação. Sem saldo para um item, nenhum item é reservado. Saldo disponível = saldo físico menos quantidade reservada. Restrições impedem saldo físico negativo ou reserva maior que o físico.
- **RN-05.** Aprovação converte reserva em saída única. Cancelamento definitivo ou expiração libera apenas a reserva ativa. Ajustes de estoque preservam quantidade já reservada. Movimentos são acrescentados ao histórico, sempre com ator ou ação de sistema. Uma chave única por item e tipo de evento impede repetição da mesma saída/liberação.
- **RN-06.** O projeto adota 10 minutos como valor inicial configurável em `STOCK_RESERVATION_MINUTES`. O caso de uso recebe a duração da aplicação, calcula o vencimento na criação e persiste o instante. Repetições e primeira recusa preservam o vencimento original. O vencimento é exclusivo para abrir ou reenviar pagamento. A varredura periódica em lotes e a verificação no comando de pagamento compartilham a regra de expiração. Pedido vencido sem tentativa aberta pode ser cancelado e liberado imediatamente. Com tentativa em aberto, aplica-se a reconciliação da RN-16.

## Pagamento e repetição

- **RN-07.** Tentativas comerciais numeradas 1 e 2. Se a primeira for recusada, o pedido segue `AGUARDANDO_PAGAMENTO` e mantém a reserva. Segunda recusa fecha o pedido como `CANCELADO` e libera a reserva. Uma aprovação em qualquer tentativa avança para `PAGAMENTO_APROVADO` e baixa o estoque.
- **RN-08.** Indisponibilidade e timeout retornam falha técnica, preservam o número da tentativa e são registrados separadamente. Uma tentativa aberta pode ser retomada com a mesma chave e referência. Consultar/repetir no gateway usa a mesma referência. Para testes, um perfil sintético configurado no servidor escolhe o resultado por cenário. Nenhuma rota recebe dados financeiros reais ou permite ao consumidor informar um resultado de aprovação.
- **RN-09.** Chave de idempotência obrigatória na criação e no pagamento. Escopo = ator, operação e chave. O servidor compara o conteúdo normalizado incluindo o recurso-alvo. Mesma chave e conteúdo retornam o recurso/resultado registrado, após revalidar autorização. Reutilização com conteúdo ou alvo diferente retorna 409. Uma operação em curso retorna 409 com indicação de retry. Após falha técnica, repetir a mesma chave retoma a tentativa original com a referência já persistida, sem nova tentativa comercial. Para a segunda tentativa após recusa efetiva é necessária outra chave.
- **RN-10.** A abertura da tentativa trava o pedido e garante no máximo uma tentativa aberta. A chamada externa ocorre após a primeira transação. A finalização torna a registrar a decisão sob trava do pedido, verifica se a tentativa já foi finalizada e aplica pagamento, estado, movimentos e auditoria na mesma transação. Replays de decisões finalizadas não modificam estoque, status ou histórico novamente.

## Transições do pedido

| Estado atual | Ação e condição | Estado após | Efeito no estoque |
| --- | --- | --- | --- |
| — | Criação válida | `AGUARDANDO_PAGAMENTO` | Reserva |
| `AGUARDANDO_PAGAMENTO` | Primeira recusa antes do vencimento | Mesmo estado | Mantém |
| `AGUARDANDO_PAGAMENTO` | Falha técnica | Mesmo estado | Mantém |
| `AGUARDANDO_PAGAMENTO` | Aprovação | `PAGAMENTO_APROVADO` | Baixa definitiva |
| `AGUARDANDO_PAGAMENTO` | Segunda recusa, expiração segura ou cancelamento autorizado sem tentativa aberta | `CANCELADO` | Libera |
| `PAGAMENTO_APROVADO` | Cozinha inicia preparo | `EM_PREPARO` | — |
| `EM_PREPARO` | Cozinha conclui preparo | `PRONTO` | — |
| `PRONTO` | Atendente confirma entrega ou retirada | `ENTREGUE` | — |

- **RN-11.** `ENTREGUE` e `CANCELADO` são terminais. Cliente titular, gerente da unidade ou administrador podem cancelar antes de aprovação e sem tentativa aberta, com motivo categorizado. Não há cancelamento pós-aprovação no primeiro recorte: estorno e decisão sobre descarte ou retorno de itens preparados ficam vinculados à futura política de devolução. Transição inválida retorna 409.
- **RN-12.** Cada mudança grava histórico da transição com origem, destino, motivo, ator e instante. Criação, cancelamento, resultado de pagamento, acesso à auditoria e alterações de estoque geram registros de auditoria com `requestId`. Uma recusa inicial ou falha técnica aparece no histórico de tentativas e na auditoria, sem criar transição fictícia.

## Fidelização, promoções e matriz

- **RN-13.** A finalidade opcional `FIDELIZACAO` exige concessão do próprio cliente na versão vigente. A entrega de pedido identificado gera crédito uma vez, se a adesão estiver vigente naquele momento. O padrão é um ponto por real inteiro e o benefício demonstrativo custa dez pontos. A revogação suspende crédito e resgate e mantém a leitura do histórico próprio. Pedidos anônimos e cancelados ficam sem crédito. O resgate grava débito idempotente e preserva os valores do pedido. Consulte as [decisões demonstrativas e de privacidade](privacidade-fidelizacao.md).
- **RN-14.** Futuras campanhas terão escopo, vigência, critérios de elegibilidade e política de cumulatividade. Possíveis modelos incluem desconto progressivo por faixa ou benefício por frequência. Vigência, segmentos, percentuais e precedência serão aprovados antes de implementação. O MVP não coleta idade para segmentação.
- **RN-15.** O administrador consulta agregados da rede e o gerente consulta somente a própria unidade. Pedidos usam a data de criação, vendas usam a entrega, tentativas usam o início e falhas técnicas usam a ocorrência. Estoque é uma fotografia das ofertas locais. Consulte as [definições e filtros dos indicadores](indicadores.md).

## Reconciliação de pagamento incerto

- **RN-16.** Estratégia implementada no fluxo crítico. Na abertura de uma tentativa, a aplicação persiste `reconcile_by = expires_at + janela_de_reconciliação`. A configuração inicial da janela é 120 segundos. O mock persiste, por referência única, a primeira decisão comercial ou um encerramento irreversível `NOT_PROCESSED`. O caminho de transporte simula falhas antes ou depois dessa gravação.
- Antes do limite, o reconciliador consulta o registro de referência. Se já houver aprovação, aplica baixa e confirma o pedido, mesmo depois do vencimento. Com recusa, aplica a regra usual e cancela se o prazo já expirou. Sem decisão, aguarda a janela ou permite retomar a mesma referência enquanto a reserva estiver válida.
- No limite, o método interno `resolve_or_close` do mock serializa por referência com a própria operação de decisão. Retorna a decisão durável que venceu a disputa ou insere `NOT_PROCESSED` como estado terminal. Um envio tardio com essa referência recebe o estado terminal sem criar aprovação. Após confirmação de `NOT_PROCESSED`, a aplicação encerra a tentativa técnica e cancela o pedido com liberação atômica de estoque. Não conta como recusa comercial.
- A varredura roda em intervalo configurável de 15 segundos por padrão e usa a via interna do mock, independente das falhas injetadas no envio. Em condições normais, processa a resolução na primeira varredura disponível após o limite. Durante indisponibilidade do PostgreSQL a confirmação aguarda o retorno do banco. A varredura retoma os vencidos por ordem de prazo e reaplica decisões idempotentemente. Falhas da própria varredura são registradas em log estruturado. Alertas e métricas de atraso ficam para evolução operacional.
