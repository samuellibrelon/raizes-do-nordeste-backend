"""Provisiona identidades fictícias para a demonstração local."""

from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import Engine
from sqlalchemy.dialects.postgresql import insert

from raizes.config import Settings
from raizes.domain.identity import PrincipalKind, Role
from raizes.infrastructure.database import build_engine
from raizes.infrastructure.models import PrincipalRow, UnitRow
from raizes.infrastructure.security import ArgonPasswords
from raizes.infrastructure.seed_commerce import seed_commerce


def seed_demo(engine: Engine, password: str) -> None:
    recife = uuid5(NAMESPACE_URL, "raizes-demo/unidade/recife")
    caruaru = uuid5(NAMESPACE_URL, "raizes-demo/unidade/caruaru")
    demo_users = (
        ("cliente", Role.CUSTOMER, None),
        ("matriz", Role.ADMIN, None),
        ("gerente", Role.MANAGER, recife),
        ("gerente-caruaru", Role.MANAGER, caruaru),
        ("atendente", Role.ATTENDANT, recife),
        ("cozinha", Role.KITCHEN, recife),
        ("totem", None, recife),
    )
    passwords = ArgonPasswords()
    records = [
        {
            "id": uuid5(NAMESPACE_URL, f"raizes-demo/principal/{nickname}"),
            "kind": PrincipalKind.HUMAN if role is not None else PrincipalKind.DEVICE,
            "role": role,
            "unit_id": unit,
            "login": f"{nickname}@example.com",
            "password_hash": passwords.hash(password),
        }
        for nickname, role, unit in demo_users
    ]
    with engine.begin() as conn:
        conn.execute(
            insert(UnitRow)
            .values(
                [
                    {"id": recife, "name": "Recife Centro", "region": "PE"},
                    {"id": caruaru, "name": "Caruaru Centro", "region": "PE"},
                ]
            )
            .on_conflict_do_nothing(index_elements=[UnitRow.id])
        )
        conn.execute(
            insert(PrincipalRow)
            .values(records)
            .on_conflict_do_nothing(index_elements=[PrincipalRow.login])
        )


def main() -> None:
    settings = Settings()
    password = (
        settings.demo_password.get_secret_value() if settings.demo_password else ""
    )
    if not 12 <= len(password) <= 128:
        raise SystemExit(
            "Defina DEMO_PASSWORD com 12 a 128 caracteres para o seed local."
        )
    engine = build_engine(settings.database_url)
    try:
        seed_demo(engine, password)
        seed_commerce(engine, password)
        print("Seed sintético processado.")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
