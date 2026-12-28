# Classes, módulos e responsabilidades do núcleo

```mermaid
classDiagram
    class OrderRow {
        id
        channel
        status
        total
        expires_at
    }
    class ItemRow {
        product_id
        quantity
        unit_price
    }
    class PaymentRow {
        number
        reference
        status
        reconcile_by
    }
    class StockRow {
        on_hand
        reserved
    }
    class ReservationRow {
        status
        closed_at
    }
    class UnitRow {
        id
        region
        active
    }
    class ProductRow {
        sku
        active
    }
    class OfferRow {
        unit_price
        active
    }
    class Principal {
        kind
        role
        unit_id
        can_access_unit()
    }
    class Orders {
        <<module>>
        create_order()
        change_status()
        cancel_order()
        close_reservations()
    }
    class Payments {
        request_payment()
        reconcile_due()
        reconcile_order()
    }
    class PaymentGateway {
        <<interface>>
        request()
        lookup()
        resolve_or_close()
    }
    class PostgresMockGateway
    class ConsentRow {
        purpose
        notice_version
        decision
        occurred_at
    }
    class LoyaltyEntryRow {
        kind
        points
        order_id
    }
    class LoyaltyPolicy {
        credit()
        consent_state()
    }
    class OperationalReports {
        operations()
        inventory()
    }
    UnitRow "1" -- "0..*" OrderRow
    UnitRow "1" -- "0..*" OfferRow
    ProductRow "1" -- "0..*" OfferRow
    OfferRow "1" -- "1" StockRow
    OfferRow "1" -- "0..*" ItemRow
    OrderRow "1" *-- "1..*" ItemRow
    ItemRow "1" *-- "1" ReservationRow
    OrderRow "1" -- "0..2" PaymentRow
    OrderRow "0..*" --> "1" Principal : criado por
    OrderRow "0..*" --> "0..1" Principal : titular
    Orders ..> OrderRow : coordena estados
    Orders ..> StockRow : reserva ou libera
    Payments ..> Orders : confirma ou cancela
    Payments ..> PaymentGateway : usa
    PostgresMockGateway ..|> PaymentGateway
    Principal "1" -- "0..*" ConsentRow
    Principal "1" -- "0..*" LoyaltyEntryRow
    ConsentRow "1" -- "0..*" LoyaltyEntryRow
    OrderRow "0..1" -- "0..1" LoyaltyEntryRow : credito
    Orders ..> LoyaltyPolicy : avalia entrega
    OperationalReports ..> OrderRow : agrega por escopo
    OperationalReports ..> PaymentRow : separa tentativas
    OperationalReports ..> StockRow : observa saldo atual
```

O diagrama representa tipos e módulos Python. As cardinalidades são exercidas pelo repositório e pelas chaves do banco. As invariantes de saldo e transição ficam em `domain/commerce.py`. As classes de mapeamento guardam dados e os casos de uso aplicam as regras dentro das transações.
