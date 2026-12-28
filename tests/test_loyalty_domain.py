from decimal import Decimal

from raizes.application.indicators import percent
from raizes.domain.loyalty import ConsentState, Decision, LoyaltyPolicy


def test_credit_uses_whole_reais_and_configured_multiplier():
    policy = LoyaltyPolicy("2026-01", 3, 10)
    assert policy.credit(Decimal("12.99")) == 36
    assert policy.credit(Decimal("0.99")) == 0


def test_consent_requires_current_version_and_respects_revocation():
    policy = LoyaltyPolicy("2026-02", 1, 10)
    assert policy.consent_state(None, None) == ConsentState.MISSING
    assert policy.consent_state("2026-01", Decision.GRANT) == ConsentState.OUTDATED
    assert policy.consent_state("2026-01", Decision.REVOKE) == ConsentState.REVOKED
    assert policy.consent_state("2026-02", Decision.GRANT) == ConsentState.ACTIVE


def test_rates_distinguish_zero_observed_from_no_denominator():
    assert percent(0, 0) is None
    assert percent(0, 3) == "0.00"
    assert percent(1, 3) == "33.33"
