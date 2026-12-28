"""Serialização por titular e consultas do histórico de fidelidade."""

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from raizes.domain.loyalty import PURPOSE
from raizes.infrastructure.loyalty_models import ConsentRow, LoyaltyEntryRow
from raizes.infrastructure.models import PrincipalRow


class LoyaltyStore:
    def __init__(self, session):
        self.session = session

    def lock_customer(self, customer_id, *, read=False):
        statement = (
            select(PrincipalRow)
            .where(PrincipalRow.id == customer_id)
            .with_for_update(read=read)
            .execution_options(populate_existing=True)
        )
        return self.session.scalar(statement)

    def latest(self, customer_id):
        return self.session.scalar(
            select(ConsentRow)
            .where(
                ConsentRow.customer_id == customer_id,
                ConsentRow.purpose == PURPOSE,
            )
            .order_by(ConsentRow.sequence.desc())
            .limit(1)
        )

    def _history(self, model, customer_id, page, limit, *predicates):
        entries = select(model).where(model.customer_id == customer_id, *predicates)
        total = self.session.scalar(
            select(func.count()).select_from(entries.subquery())
        )
        records = self.session.scalars(
            entries.order_by(model.sequence.desc())
            .offset((page - 1) * limit)
            .limit(limit)
        ).all()
        return records, total

    def consents(self, customer_id, page, limit):
        return self._history(
            ConsentRow, customer_id, page, limit, ConsentRow.purpose == PURPOSE
        )

    def ledger(self, customer_id, page, limit):
        return self._history(LoyaltyEntryRow, customer_id, page, limit)

    def balance(self, customer_id):
        total = self.session.scalar(
            select(func.coalesce(func.sum(LoyaltyEntryRow.points), 0)).where(
                LoyaltyEntryRow.customer_id == customer_id
            )
        )
        # O PostgreSQL devolve NUMERIC para SUM(BIGINT). Pontos são inteiros no contrato e no replay JSON.
        return int(total)

    def credit_once(self, customer_id, order_id, consent_id, points):
        statement = (
            insert(LoyaltyEntryRow)
            .values(
                customer_id=customer_id,
                order_id=order_id,
                consent_id=consent_id,
                points=points,
                kind="CREDITO",
            )
            .on_conflict_do_nothing(index_elements=[LoyaltyEntryRow.order_id])
            .returning(LoyaltyEntryRow.id)
        )
        return self.session.scalar(statement)
