# DER físico do núcleo

```mermaid
erDiagram
    UNITS o|--o{ PRINCIPALS : vincula
    UNITS ||--o{ OFFERS : tem
    PRODUCTS ||--o{ OFFERS : compoe
    OFFERS ||--|| STOCK_BALANCES : controla
    UNITS ||--o{ ORDERS : recebe
    PRINCIPALS ||--o{ ORDERS : origina
    PRINCIPALS o|--o{ ORDERS : titular
    ORDERS ||--|{ ORDER_ITEMS : inclui
    OFFERS ||--o{ ORDER_ITEMS : precifica
    ORDER_ITEMS ||--|| STOCK_RESERVATIONS : reserva
    ORDER_ITEMS o|--o{ STOCK_MOVEMENTS : motiva
    STOCK_BALANCES ||--o{ STOCK_MOVEMENTS : movimenta
    PRINCIPALS o|--o{ STOCK_MOVEMENTS : executa
    ORDERS ||--o{ PAYMENT_ATTEMPTS : recebe
    PAYMENT_ATTEMPTS ||--o{ PAYMENT_EVENTS : registra
    ORDERS ||--o{ ORDER_STATUS_HISTORY : transita
    PRINCIPALS o|--o{ ORDER_STATUS_HISTORY : altera
    PRINCIPALS o|--o{ AUDIT_EVENTS : atua
    PRINCIPALS ||--o{ CONSENT_EVENTS : manifesta
    PRINCIPALS ||--o{ LOYALTY_ENTRIES : possui
    CONSENT_EVENTS ||--o{ LOYALTY_ENTRIES : fundamenta
    ORDERS o|--o| LOYALTY_ENTRIES : origina_credito
    UNITS o|--o{ AUDIT_EVENTS : delimita
    PRINCIPALS ||--o{ IDEMPOTENCY_RECORDS : solicita
    ORDERS o|--o{ IDEMPOTENCY_RECORDS : referencia
    PAYMENT_ATTEMPTS o|--o{ IDEMPOTENCY_RECORDS : referencia
    STOCK_MOVEMENTS o|--o{ IDEMPOTENCY_RECORDS : referencia
    UNITS {
        uuid id PK
        string region
        boolean active
    }
    PRINCIPALS {
        uuid id PK
        uuid unit_id FK
        string kind
        string role
        string login UK
    }
    PRODUCTS {
        uuid id PK
        string sku UK
    }
    OFFERS {
        uuid unit_id PK,FK
        uuid product_id PK,FK
        decimal unit_price
        boolean active
    }
    STOCK_BALANCES {
        uuid unit_id PK,FK
        uuid product_id PK,FK
        int on_hand
        int reserved
    }
    ORDERS {
        uuid id PK
        uuid unit_id FK
        uuid customer_id FK
        uuid created_by FK
        string channel
        string status
        decimal total
        timestamp expires_at
    }
    ORDER_ITEMS {
        uuid order_id PK,FK
        uuid product_id PK,FK
        uuid unit_id FK
        int quantity
        decimal unit_price
    }
    STOCK_RESERVATIONS {
        uuid order_id PK,FK
        uuid product_id PK,FK
        string status
    }
    STOCK_MOVEMENTS {
        uuid id PK
        uuid unit_id FK
        uuid product_id FK
        uuid order_id FK
        uuid actor_id FK
        string kind
        int quantity
    }
    PAYMENT_ATTEMPTS {
        uuid id PK
        uuid order_id FK
        int number
        uuid reference UK
        string status
        decimal amount
        timestamp reconcile_by
        int dispatches
    }
    MOCK_GATEWAY_OUTCOMES {
        uuid reference PK
        string outcome
        timestamp recorded_at
    }
    PAYMENT_EVENTS {
        uuid id PK
        uuid attempt_id FK
        string kind
    }
    ORDER_STATUS_HISTORY {
        uuid id PK
        uuid order_id FK
        uuid actor_id FK
        string to_status
    }
    AUDIT_EVENTS {
        uuid id PK
        uuid actor_id FK
        uuid unit_id FK
        string action
        uuid request_id
    }
    CONSENT_EVENTS {
        uuid id PK
        uuid customer_id FK
        bigint sequence UK
        string purpose
        string notice_version
        string decision
        timestamp occurred_at
    }
    LOYALTY_ENTRIES {
        uuid id PK
        uuid customer_id FK
        uuid order_id FK,UK
        uuid consent_id FK
        bigint sequence UK
        string kind
        bigint points
        string benefit
        timestamp occurred_at
    }
    IDEMPOTENCY_RECORDS {
        uuid actor_id PK,FK
        string operation PK
        string key PK
        uuid order_id FK
        uuid attempt_id FK
        uuid movement_id FK
    }
```

`PAYMENT_ATTEMPTS` tem cardinalidade máxima 2 por pedido, restrita por número e unicidade. `MOCK_GATEWAY_OUTCOMES` se correlaciona por referência com a tentativa, sem chave estrangeira no simulador. FKs compostas, índices e regras adicionais constam do [modelo de dados](../modelo-de-dados.md).
