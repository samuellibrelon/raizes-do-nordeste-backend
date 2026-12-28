# Sequência do fluxo crítico

```mermaid
sequenceDiagram
    actor C as Canal autorizado
    participant A as API e aplicação
    participant D as PostgreSQL
    participant G as Gateway mock
    participant R as Varredura de reservas
    C->>A: POST /pedidos com chave e canal
    A->>D: Validar disponibilidade, reservar e criar pedido em uma transação
    A-->>C: 201 AGUARDANDO_PAGAMENTO
    C->>A: POST /pedidos/{id}/pagamentos com chave
    A->>D: Autorizar, verificar prazo e criar ou retomar tentativa
    alt Resultado anterior na mesma chave
        A-->>C: Reproduzir resposta registrada
    else Nova execução ou recuperação
        A->>G: Enviar com referência estável, fora da transação do pedido
        G->>D: Persistir decisão por referência em transação independente
        alt Aprovação
            G-->>A: Aprovado
            A->>D: Confirmar pagamento, baixar estoque e gravar estado e auditoria
            A-->>C: 201 PAGAMENTO_APROVADO
        else Recusa
            G-->>A: Recusado
            A->>D: Registrar recusa e manter reserva se primeira no prazo
            Note over A,D: Na segunda recusa ou recusa após o prazo, cancelar e liberar
            A-->>C: 201 com decisão recusada e estado do pedido
        else Falha técnica
            A->>D: Registrar falha e preservar tentativa e reserva
            A-->>C: 503 ou 504, retomar com a mesma chave
        end
    end
    R->>A: Processar reserva vencida
    alt Tentativa aberta
        A->>G: Consultar decisão ou selar referência no limite
        G-->>A: Decisão durável ou NOT_PROCESSED terminal
        A->>D: Aplicar decisão e efeitos em transação única
    else Sem tentativa aberta
        A->>D: Cancelar pedido vencido e liberar reserva
    end
    opt Pedido aprovado e pronto após preparo
        C->>A: Atendente confirma entrega na unidade
        A->>D: Gravar ENTREGUE, histórico e crédito único se consentimento vigente
        A-->>C: Pedido entregue
    end
```

As alterações de estoque e status são feitas em transações separadas da chamada ao mock. Trava do pedido e restrições do banco protegem a finalização de chamadas concorrentes.
