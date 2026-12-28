from uuid import uuid4

import pytest

from raizes.domain.commerce import (
    OPERATIONAL_TRANSITIONS,
    Channel,
    OrderStatus,
    available,
    permitted_channels,
)
from raizes.domain.identity import Principal, PrincipalKind, Role


@pytest.mark.parametrize(
    ("kind", "role", "channels"),
    [
        (
            PrincipalKind.HUMAN,
            Role.CUSTOMER,
            {Channel.APP, Channel.PICKUP, Channel.WEB},
        ),
        (PrincipalKind.HUMAN, Role.ATTENDANT, {Channel.BALCAO}),
        (PrincipalKind.DEVICE, None, {Channel.TOTEM}),
        (PrincipalKind.HUMAN, Role.MANAGER, set()),
        (PrincipalKind.HUMAN, Role.ADMIN, set()),
    ],
)
def test_channels_depend_on_authenticated_principal(kind, role, channels):
    principal = Principal(
        uuid4(), kind, role, None, "ficticio@example.com", "hash-ficticio"
    )
    assert permitted_channels(principal) == channels


def test_operational_state_machine_requires_adjacent_stage_and_role():
    assert OPERATIONAL_TRANSITIONS == {
        OrderStatus.PREPARING: (OrderStatus.PAID, Role.KITCHEN),
        OrderStatus.READY: (OrderStatus.PREPARING, Role.KITCHEN),
        OrderStatus.DELIVERED: (OrderStatus.READY, Role.ATTENDANT),
    }
    assert available(5, 3) == 2
