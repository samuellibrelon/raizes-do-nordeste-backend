# Máquina de estados do pedido

```mermaid
stateDiagram-v2
    [*] --> AGUARDANDO_PAGAMENTO: pedido criado e estoque reservado
    AGUARDANDO_PAGAMENTO --> AGUARDANDO_PAGAMENTO: primeira recusa no prazo ou falha técnica
    AGUARDANDO_PAGAMENTO --> PAGAMENTO_APROVADO: aprovação confirmada e baixa única
    AGUARDANDO_PAGAMENTO --> CANCELADO: segunda recusa, expiração segura, referência selada ou cancelamento permitido
    PAGAMENTO_APROVADO --> EM_PREPARO: cozinha inicia
    EM_PREPARO --> PRONTO: cozinha conclui
    PRONTO --> ENTREGUE: atendente confirma
    ENTREGUE --> [*]
    CANCELADO --> [*]
```

O laço indica que o pedido conserva o estado. As ocorrências são gravadas na tentativa e na auditoria. A política de expiração não libera reservas com resultado incerto. As regras completas estão em [transições](../regras-de-negocio.md#transições-do-pedido).
