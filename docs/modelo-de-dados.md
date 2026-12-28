# Modelo de domínio e dados

Os enums e regras de canal e transição ficam em `domain/commerce.py`. Os casos de uso em `application` coordenam `OrderRow`, `PaymentRow` e `StockRow` usando o repositório SQLAlchemy. `OfferRow` relaciona unidade e SKU com preço e disponibilidade local. As migrations `0001_foundation`, `0002_commerce`, `0003_loyalty` e `0004_indicators` são a referência física. O [diagrama de classes](diagramas/classes.md) representa as responsabilidades, e o [DER](diagramas/der.md) representa as tabelas.

| Tabela | Chaves e atributos centrais | Restrições de integridade |
| --- | --- | --- |
| `units` | PK `id`, `name`, `region`, `active` | Nome não vazio, região obrigatória |
| `principals` | PK `id`, FK opcional `unit_id`, `kind`, `role`, `login`, `password_hash`, `active` | Login normalizado único. Cliente e admin sem unidade, perfis operacionais com unidade. Totem com unidade e papel humano nulo |
| `products` | PK `id`, `sku`, `name`, `active` | SKU único, variantes identificadas por SKU distinto |
| `offers` | PK e FKs `(unit_id, product_id)`, `unit_price`, `active` | Preço positivo, uma oferta por unidade e produto |
| `stock_balances` | PK/FK `(unit_id, product_id)` para `offers`, `on_hand`, `reserved` | `0 <= reserved <= on_hand`. Criar junto da oferta destinada à venda |
| `orders` | PK `id`, FK `unit_id`, FKs `customer_id` opcional e `created_by`, `channel`, `status`, `total`, `expires_at`, `created_at` | Enum de canal e status, `UNIQUE(id, unit_id)`, titular obrigatório nos canais de cliente, vencimento posterior à criação, total positivo |
| `order_items` | PK `(order_id, product_id)`, `unit_id`, `quantity`, `unit_price` | FK composta `(order_id, unit_id)` para pedido e `(unit_id, product_id)` para oferta. Quantidade e preço positivos |
| `stock_reservations` | PK/FK `(order_id, product_id)` para item, `status`, `closed_at` | Quantidade vem do item imutável. Estado `ACTIVE`, `CONSUMED` ou `RELEASED`, coerente com `closed_at`. Prazo vem de `orders.expires_at` |
| `stock_movements` | PK `id`, FK `(unit_id, product_id)` ao saldo, FK opcional `(order_id, unit_id)` ao pedido e `(order_id, product_id)` ao item, FK opcional `actor_id`, `kind`, `quantity`, `reason`, `created_at` | Quantidade positiva. `RESERVE`, `RELEASE` e `SALE` referenciam o item. `ADJUST_IN` e `ADJUST_OUT` exigem ator. Índice único parcial `(order_id, product_id, kind)` para eventos de pedido |
| `payment_attempts` | PK `id`, FK `order_id`, `number`, UUID `reference`, `status`, `amount`, `started_at`, `decided_at`, `reconcile_by`, `dispatches` | `number IN (1, 2)`, `UNIQUE(order_id, number)`, referência única. Estados `PENDING`, `TECHNICAL_FAILURE`, `APPROVED`, `DECLINED`, `NOT_PROCESSED`. Índices parciais garantem uma tentativa aberta e no máximo uma aprovação por pedido. `dispatches` conta chamadas de transporte dentro da tentativa |
| `payment_events` | PK `id`, FK `attempt_id`, `kind`, `request_id`, `occurred_at` | Registra chamadas e resultados técnicos com código controlado. Uma decisão final é atribuída à tentativa, sem payload de provedor |
| `mock_gateway_outcomes` | PK `reference`, `outcome`, `recorded_at` | Estado terminal `APPROVED`, `DECLINED` ou `NOT_PROCESSED`. Escrita idempotente pelo adaptador mock em transação própria. Associação por referência, sem FK transacional com o pedido para representar a fronteira do provedor |
| `idempotency_records` | PK `(actor_id, operation, key)`, FKs opcionais `order_id`/`attempt_id`/`movement_id`, `payload_fingerprint`, `response_status`, `response_body`, `created_at` | Recurso e resultado sanitizado. Retomada de erro técnico vincula a tentativa já criada. Preencher resultado terminal junto da operação que ele representa |
| `order_status_history` | PK `id`, FK `order_id`, FK opcional `actor_id`, `from_status`, `to_status`, `reason`, `occurred_at` | Estado anterior nulo apenas na criação. Transição validada sob trava pelo serviço |
| `audit_events` | PK `id`, FKs opcionais `actor_id` e `unit_id`, `resource_type`, `resource_id`, `action`, `result`, `request_id`, `occurred_at` | Eventos acrescentados com escopo, identificadores e campos controlados. Nenhum snapshot de dados pessoais |

IDs de domínio são UUIDs, horários usam `TIMESTAMPTZ` e valores monetários `NUMERIC(12,2)`. Índices de pedidos partem dos recortes de unidade, titular e canal com `created_at` e `id` como ordenação estável. A expiração procura `AGUARDANDO_PAGAMENTO` por `expires_at`. Vínculos por FK preservam o histórico. Invariantes que cruzam tabelas, como valor da tentativa igual ao total e quantidade reservada igual à do item, são garantidas pelo serviço na mesma transação. `alembic check` validou a ausência de diferenças autogeráveis entre o banco migrado e os modelos.

| Tabela complementar | Chaves e atributos centrais | Restrições |
| --- | --- | --- |
| `consent_events` | PK `id`, FK `customer_id`, `sequence`, `purpose`, `notice_version`, `decision`, `occurred_at` | Sequência e par `(id, customer_id)` únicos. Finalidade e decisão limitadas às opções implementadas. |
| `loyalty_entries` | PK `id`, FK `customer_id`, FKs compostas com `orders` e `consent_events`, `sequence`, `kind`, `points`, `benefit`, `occurred_at` | Crédito positivo e único por pedido entregue. Resgate negativo com benefício definido. A FK composta impede usar pedido ou consentimento de outro titular. Saldo é a soma dos lançamentos, serializada por titular nos comandos de escrita. |

O modelo de promoção permanece conceitual, com campanha ligada a ofertas, canais ou unidades. Os indicadores leem tabelas transacionais e não introduzem armazenamento analítico próprio. `0004_indicators` protege a unicidade de entrega por pedido e adiciona índices por data e escopo aos fatos consultados.
