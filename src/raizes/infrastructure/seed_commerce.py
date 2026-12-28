"""Catálogo local e identidades de cenários para demonstração reproduzível."""

from decimal import Decimal
from uuid import uuid4

from sqlalchemy.dialects.postgresql import insert

from raizes.domain.demo import demo_id
from raizes.domain.identity import PrincipalKind, Role
from raizes.infrastructure.commerce_models import (
    MovementRow,
    OfferRow,
    ProductRow,
    StockRow,
)
from raizes.infrastructure.models import PrincipalRow
from raizes.infrastructure.security import ArgonPasswords

SCENARIO_USERS = (
    "recusa-aprova",
    "duas-recusas",
    "timeout-antes",
    "timeout-depois",
    "indisponivel",
)


def seed_commerce(engine, password):
    recife = demo_id("unidade", "recife")
    caruaru = demo_id("unidade", "caruaru")
    admin = demo_id("principal", "matriz")
    scenarios = ArgonPasswords()
    with engine.begin() as conn:
        conn.execute(
            insert(PrincipalRow)
            .values(
                id=demo_id("principal", "cozinha-caruaru"),
                login="cozinha-caruaru@example.com",
                kind=PrincipalKind.HUMAN,
                role=Role.KITCHEN,
                unit_id=caruaru,
                password_hash=scenarios.hash(password),
            )
            .on_conflict_do_nothing(index_elements=[PrincipalRow.login])
        )
        for name in SCENARIO_USERS:
            conn.execute(
                insert(PrincipalRow)
                .values(
                    id=demo_id("principal", name),
                    login=f"{name}@example.com",
                    kind=PrincipalKind.HUMAN,
                    role=Role.CUSTOMER,
                    password_hash=scenarios.hash(password),
                )
                .on_conflict_do_nothing(index_elements=[PrincipalRow.login])
            )
        for sku, name, offerings in (
            (
                "CUSCUZ",
                "Cuscuz com manteiga de garrafa",
                ((recife, "12.90", True, 1000), (caruaru, "10.90", True, 1000)),
            ),
            (
                "TAPIOCA",
                "Tapioca de queijo coalho",
                ((recife, "16.00", True, 100), (caruaru, "15.00", False, 0)),
            ),
            ("BOLO-JUNINO", "Bolo de macaxeira junino", ((caruaru, "8.50", True, 60),)),
            ("SUCO-ESGOTADO", "Suco de cajá", ((recife, "7.50", True, 0),)),
        ):
            product = demo_id("produto", sku)
            conn.execute(
                insert(ProductRow)
                .values(id=product, sku=sku, name=name)
                .on_conflict_do_nothing(index_elements=[ProductRow.id])
            )
            for unit, price, active, quantity in offerings:
                key = {"unit_id": unit, "product_id": product}
                conn.execute(
                    insert(OfferRow)
                    .values(**key, unit_price=Decimal(price), active=active)
                    .on_conflict_do_nothing(
                        index_elements=[OfferRow.unit_id, OfferRow.product_id]
                    )
                )
                created = conn.scalar(
                    insert(StockRow)
                    .values(**key, on_hand=quantity, reserved=0)
                    .on_conflict_do_nothing(
                        index_elements=[StockRow.unit_id, StockRow.product_id]
                    )
                    .returning(StockRow.product_id)
                )
                if created is not None and quantity:
                    conn.execute(
                        insert(MovementRow).values(
                            **key,
                            id=uuid4(),
                            actor_id=admin,
                            kind="ADJUST_IN",
                            quantity=quantity,
                            reason="SEED",
                        )
                    )
