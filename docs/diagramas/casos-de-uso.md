# Casos de uso

![Diagrama UML do fluxo de pedidos](imagens/casos-de-uso.svg)

[Fonte PlantUML](casos-de-uso.puml)

O papel de cada ator dentro dos casos agrupados está na [matriz de permissões](../permissoes.md). O cliente do cenário pode usar a interface de um totem. Nesse caso, a API identifica o dispositivo e o pedido pode ser anônimo.

## UC-01 — Consultar cardápio e criar pedido

**Atores:** cliente, atendente ou dispositivo totem. **Pré-condições:** unidade disponível, principal autenticado para criação, canal permitido. **Pós-condições:** pedido, preço, reserva, canal e ator persistidos ou ausência de mutação se houver erro.

**Fluxo principal:** selecionar unidade, consultar ofertas, enviar itens e canal. A API valida titularidade e canal, revalida oferta e saldo sob trava, calcula total, cria o pedido e retorna 201. **Alternativas:** balcão ou totem sem titular. Repetição idempotente recupera o pedido. **Exceções:** 401, 403, 404 de recurso, 409 de disponibilidade ou chave reutilizada e 422 de entrada inválida. **Regras:** RN-01 a RN-06 e RN-09.

## UC-02 — Solicitar pagamento mock

**Atores:** cliente titular, atendente de balcão, dispositivo totem e gateway simulado. **Pré-condições:** pedido visível em `AGUARDANDO_PAGAMENTO`, chave idempotente e prazo válido para nova tentativa. **Pós-condições:** pagamento registrado separadamente e pedido, estoque e auditoria consistentes.

**Fluxo principal:** solicitar pagamento, persistir tentativa e referência, enviar ao gateway, aplicar aprovação com saída do estoque e retornar 201. **Alternativas:** primeira recusa retorna 201 com decisão recusada e reserva mantida. Segunda recusa cancela e libera em transação. **Exceções:** 404 para pedido invisível, 409 para prazo, estado ou concorrência, 503 para indisponibilidade e 504 para timeout. A retomada usa a mesma referência. **Regras:** RN-05 a RN-10 e RN-12.

## UC-03 — Acompanhar e operar pedido

**Atores:** cliente, totem, atendente, cozinha, gerente e administrador. **Pré-condições:** pedido visível ao principal e perfil adequado à operação. **Pós-condições:** consulta projetada para o perfil ou nova transição auditada. **Fluxo principal:** cliente acompanha o próprio pedido, cozinha inicia e conclui preparo após aprovação, atendente confirma a entrega. **Alternativas:** operação consulta pedidos da unidade por canal e status. **Exceções:** 403, 404 ou 409 para transição indisponível. **Regras:** RN-01, RN-11 e RN-12.

## UC-04 — Cancelar pedido elegível

**Atores:** titular, gerente ou administrador. **Pré-condições:** pedido visível, aguardando pagamento e sem tentativa aberta. **Pós-condições:** estado terminal, reserva liberada e ação auditada. **Fluxo principal:** enviar motivo, validar elegibilidade sob trava, cancelar, liberar e responder. **Alternativa:** expiração e segunda recusa cancelam por ação do sistema. **Exceções:** 404 para invisibilidade, 409 para estado incompatível ou tentativa aberta. **Regras:** RN-05 a RN-07, RN-11 e RN-12.
