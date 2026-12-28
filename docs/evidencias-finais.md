# Evidências finais por cenário

Execução registrada em 28/12/2026, 14:01 UTC, com Newman 6.2.1, API HTTP local e PostgreSQL 17.12 isolado. Os IDs de correlação abaixo identificam as requisições dessa rodada. O [plano](plano-de-testes.md) informa as pré-condições, entradas e saídas esperadas, e a [coleção](../postman/raizes-do-nordeste.postman_collection.json) permite repetir os cenários.

**Newman:** 74 requisições, 151 verificações e zero falhas. **Pytest:** 60 passaram, sem falhas nem testes pulados. Em um segundo banco vazio, Postman CLI 1.104.0 e Python 3.13.18 confirmaram os mesmos totais de requisições e verificações. A regressão Pytest também passou no Python 3.13.18.

A tabela preserva os IDs da rodada Newman. A [reexecução da coleção e a validação do OpenAPI](reproducao.md#verificação-do-contrato-e-da-coleção) estão documentadas separadamente.

| Cenário | Tipo | Pasta e requisição da coleção | HTTP observado | Verificações aprovadas | ID da requisição |
| --- | --- | --- | --- | --- | --- |
| T27 | + | Privacidade e fidelização / Consultar saldo creditado na entrega | 200 | Crédito de 12 pontos nas regras de demonstração | `10a2e01f-8da7-46a3-8fdb-bde3616e6fed` |
| T01 | + | Autenticação / T01 Login válido | 200 | Token Bearer emitido | `971415fe-3db2-41d9-890e-038fe4e51ab3` |
| T02 | − | Autenticação / T02 Consultar pedidos sem token | 401 | Erro padronizado | `0efd37ce-952c-48bb-8958-25121fa802ff` |
| T03 | − | Autenticação / T03 Cliente consulta auditoria | 403 | Erro padronizado | `e3754efb-16e0-4018-b590-c0c9e2d70276` |
| T04 | − | Validações / T04 Canal ausente | 422 | Erro padronizado; Campo ausente identificado | `9fa57883-2353-490e-a003-abbf3b0db896` |
| T05 | − | Validações / T05 Quantidade inválida | 422 | Erro padronizado; Quantidade inválida identificada | `a8b2b972-6dbf-4e45-bd45-46352168adab` |
| T06 | + | Fluxo de aprovação e entrega / T06 Criar pedido APP e reservar | 201 | Canal e estado persistidos | `880b402a-6083-4783-b5d6-504850c7d431` |
| T06 | + | Fluxo de aprovação e entrega / T06.1 Conferir reserva antes do pagamento | 200 | Uma reserva e nenhuma baixa para este pedido | `4a31ff0a-4048-435a-8f3f-a4c3f2271363` |
| T07 | − | Validações / T07 Produto ou unidade inexistente | 404 | Erro padronizado | `6a1525eb-08f8-402b-affe-ff079f0b11aa` |
| T08 | − | Validações / T08 Estoque insuficiente | 409 | Erro padronizado | `c036b34b-dfbf-40d5-a006-e2a3df5c60ad` |
| T09 | + | Fluxo de aprovação e entrega / T09 Aprovar na primeira tentativa | 201 | Decisão, estado e número da tentativa | `e8c8bc5a-1132-4f8f-83b1-3186f6ada69e` |
| T10 | − | Recusas e repetição / T10 Registrar primeira recusa | 201 | Decisão, estado e número da tentativa | `30398c13-684f-47be-9642-f0632ae21b48` |
| T11 | + | Recusas e repetição / T11 Aprovar a segunda tentativa | 201 | Decisão, estado e número da tentativa | `2179692e-6531-46be-8795-2fb0225b2f8e` |
| T12 | − | Recusas e repetição / T12 Recusar segunda tentativa e cancelar | 201 | Decisão, estado e número da tentativa | `e80442d2-925b-4617-9de5-54917e99f7d2` |
| T13 | + | Multicanalidade e cancelamento / T13 Filtrar pedidos por canal | 200 | Somente TOTEM, incluindo o pedido novo | `7bd99c34-3c66-4edd-a69a-c15e38464026` |
| T14 | + | Fluxo de aprovação e entrega / T14.1 Iniciar preparo | 200 | Etapa registrada | `ca6c737d-1550-433d-8adc-e2ec406a8698` |
| T14 | + | Fluxo de aprovação e entrega / T14.2 Concluir preparo | 200 | Etapa registrada | `ad841a21-7935-4dfd-8293-7153842c7540` |
| T14 | + | Fluxo de aprovação e entrega / T14.3 Entregar | 200 | Etapa registrada | `1cb9eab8-464d-4ac9-8903-c0c95c9585dc` |
| T15 | + | Fluxo de aprovação e entrega / T15 Consultar auditoria de pedido | 200 | Criação, pagamento e transições auditados | `3962b75a-b240-4d2c-8ac0-c645fb615f97` |
| T16 | − | Validações / T16 Canal inválido | 422 | Erro padronizado | `732206fc-9c2e-4a4f-9445-a8486a4f704b` |
| T17 | − | Fluxo de aprovação e entrega / T17 Cozinha tenta pular etapa | 409 | Erro padronizado | `40c77650-6a56-4cf4-88d8-9f8de046afbc` |
| T18 | + | Recusas e repetição / T18 Repetir a mesma tentativa recusada | 201 | Decisão, estado e número da tentativa; Mesmo registro de tentativa | `2565e569-5e58-464a-9f26-0ae099705c4a` |
| T19 | − | Falhas técnicas / T19.1 Simular perda da resposta do gateway | 504 | Erro padronizado | `364ef7ba-b4d3-4704-af44-08a70010baf6` |
| T19 | − | Falhas técnicas / T19.2 Recuperar decisão na mesma tentativa | 201 | Decisão, estado e número da tentativa | `b383561a-c03c-48d1-a2be-015a3c45ff98` |
| T20 | + | Multicanalidade e cancelamento / T20 Criar pedido anônimo no TOTEM | 201 | Canal e estado persistidos | `21fb0566-49c9-4a51-832f-bb2b1aabce1d` |
| T21 | − | Fluxo de aprovação e entrega / T21 Consultar pedido de outra unidade | 404 | Erro padronizado | `3c7721b6-8a84-42ec-80e6-000a2d183628` |
| T22 | + | Multicanalidade e cancelamento / T22 Titular cancela antes do pagamento | 201 | Pedido cancelado | `36f4016c-86b6-42f0-b8b9-90f3a824517f` |
| T23 | + | Privacidade e fidelização / T23.1 Conceder consentimento | 201 | Finalidade e versão registradas | `f9d59cba-1869-42ac-8ff1-905a6d4121e1` |
| T23 | + | Privacidade e fidelização / T23.2 Revogar consentimento | 201 | Revogação registrada | `7ae6cedd-67f2-4d10-bf5b-d41bcb0fc80d` |
| T23 | + | Privacidade e fidelização / T23.3 Conferir histórico de consentimentos | 200 | Concessão e revogação em ordem | `93769ca4-ccd8-441b-b6fe-2849ba4cc469` |
| T24 | − | Fluxo de aprovação e entrega / T24 Bloquear cancelamento após entrega | 409 | Erro padronizado | `17957881-0560-4d5e-8ebd-cd4da3e3b671` |
| T25 | + | Unidades e catálogo / T25 Consultar cardápio de Recife | 200 | Oferta local tem preço e o suco está esgotado | `e53b5b11-bc84-46f6-8661-d2e165ee402a` |
| T26 | − | Privacidade e fidelização / T26 Bloquear resgate sem adesão | 403 | Erro padronizado | `6bde7815-cd21-4783-a1ba-85d36049311f` |
| T27 | + | Privacidade e fidelização / T27 Entregar pedido elegível | 200 | Etapa registrada | `3d31b2ab-d878-483c-96dc-74c4c1de601c` |
| T28 | + | Privacidade e fidelização / T28 Resgatar benefício | 201 | Débito e saldo final | `6e8f0798-362a-4688-98dc-58c759f0ad8b` |
| T29 | + | Privacidade e fidelização / T29 Repetir resgate com a mesma chave | 201 | Mesmo recibo e mesmo saldo | `71fe8716-0bba-42cc-b976-06c0e0ccca33` |
| T30 | − | Privacidade e fidelização / T30 Bloquear novo resgate sem saldo | 409 | Erro padronizado | `9a2b4799-cf31-4b15-ab1f-ea5b522139b0` |
| T31 | + | Privacidade e fidelização / T31 Conferir histórico de pontos | 200 | Uma entrega credita e um resgate debita | `852c27fd-0102-4df9-9ce6-6990aaa6ab16` |
| T32 | − | Privacidade e fidelização / T32 Revogação bloqueia inclusive replay de resgate | 403 | Erro padronizado | `3bc02ec1-c290-45b4-a545-f6d96dbb708c` |
| T33 | + | Indicadores operacionais / T33 Consultar operação da unidade por período e canal | 200 | Unidade de Recife e entregas válidas; Somatório por status coincide com o total de pedidos | `893fba4c-310b-4edd-bddf-03280c1988ab` |
| T34 | + | Indicadores operacionais / T34 Matriz consulta a rede | 200 | Visão consolidada com vendas registradas | `5c025b6c-9240-4892-bec1-0bafc461f355` |
| T35 | − | Indicadores operacionais / T35 Gerente tenta consultar a rede | 403 | Erro padronizado | `935981bf-c977-442f-97c2-193617f491e0` |
| T36 | − | Indicadores operacionais / T36 Gerente tenta consultar outra unidade | 404 | Erro padronizado | `27924b16-7206-44d1-b3be-3734e77c16ff` |
| T37 | + | Indicadores operacionais / T37 Consultar estoque indisponível da unidade | 200 | Saldo consistente e apenas ofertas indisponíveis na página | `40ebd6b6-ab45-4cf9-a94a-f95e72430e92` |

Identificadores distintos na execução: **37**, com **19 positivos** e **18 negativos**. T06, T14, T19, T23 e T27 têm verificações em mais de uma requisição. A recusa de pagamento em T10 e T12 é um resultado negativo do negócio registrado com HTTP 201.

A regressão Pytest inclui validação do esquema, escopo e proteção de respostas, corridas de reserva e pagamento, reconciliação de timeout, consentimento, ledger e agregações de indicadores. Os XMLs JUnit podem ser gerados novamente pelas instruções de [reprodução](reproducao.md). Os registros publicados aqui se limitam a status, nomes de verificações e IDs de correlação.
