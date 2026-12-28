# Roteiro de demonstração técnica

Reserve de 12 a 15 minutos. Use os perfis e dados sintéticos do seed. Prepare o Swagger e a coleção em duas janelas, com o diagrama de arquitetura pronto para abrir.

## Preparação repetível

1. Crie um banco vazio dedicado a esta apresentação, com um nome novo como `raizes_demo_01`. No `psql`, use `CREATE DATABASE raizes_demo_01 OWNER raizes_dev;` com o papel criado pelo [README](../README.md#banco-de-dados).
2. Aponte `DATABASE_URL` para o banco dedicado. Aplique as migrations, execute o seed e inicie o Uvicorn. Confirme `/health/ready` e abra `/docs`.
3. Importe a [coleção](../postman/raizes-do-nordeste.postman_collection.json), configure `baseUrl` e `demoPassword`. Execute com as configurações demonstrativas padrão e mantenha a ordem para que tokens e identificadores sejam preenchidos.
4. Para o próximo ensaio, pare a API, use um novo banco vazio e repita. O seed conserva os pedidos e saldos de bancos já preenchidos. Evite reinicializar o banco pessoal ou apagar volumes existentes.

## Apresentação

| Tempo | Apresente | O que observar ao vivo |
| --- | --- | --- |
| 0–2 min | Rede fictícia com unidades e canais diferentes. Mostre o [diagrama de arquitetura](diagramas/imagens/arquitetura.svg). | Monólito modular, integração por porta de gateway e PostgreSQL separado da interface HTTP. |
| 2–4 min | Autentique cliente, cozinha, atendente, gerente de Recife e matriz na pasta **Autenticação**. Consulte cardápios de Recife e Caruaru. | Preço local do cuscuz e disponibilidade por unidade. O cardápio público mostra disponibilidade, enquanto o gerente consulta os saldos da sua unidade. |
| 4–7 min | Execute T06, T06.1 e T09 na pasta **Fluxo de aprovação e entrega**. | Pedido com canal `APP`, reserva antes do pagamento e movimento `SALE` vinculado ao pedido após a aprovação. Mostre que o gateway é simulado. |
| 7–9 min | Execute T17, T14.1–T14.3 e T15. | Pular o preparo retorna 409. Cozinha inicia e conclui o preparo, atendente entrega. Auditoria mostra criação, pagamento e mudanças de status. |
| 9–10 min | Mostre a primeira recusa, o replay com a mesma chave e a segunda decisão, ou o fluxo de duas recusas. | Primeira recusa preserva a reserva. Repetição conserva a tentativa. Segunda recusa terminal libera a reserva. |
| 10–12 min | Execute **Privacidade e fidelização**. | Adesão, crédito após a entrega, resgate de benefício demonstrativo e revogação. O resgate não aplica desconto ao pedido. |
| 12–14 min | Execute **Indicadores operacionais** e abra o [plano de testes](plano-de-testes.md). | Matriz enxerga vendas e tentativas da rede. Gerente tem escopo local. Mostre os testes de concorrência e o ADR sobre referência durável. |

Para executar apenas parte do roteiro pela interface do Postman, rode primeiro **Autenticação** e **Unidades e catálogo** e mantenha as requisições de preparação dos pedidos. A execução integral da coleção é o caminho mais rápido para reproduzir os cenários de avaliação.

Para explicar os trade-offs, relacione a trava por produto e unidade à prevenção de reserva excedente, e a tentativa durável à recuperação após timeout. Use o [diagrama de sequência](diagramas/imagens/sequencia.svg) e os [ADRs](adr/README.md). A demonstração usa HTTP local, dados sintéticos e um gateway que registra decisões simulado em PostgreSQL.
