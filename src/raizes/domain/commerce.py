"""Estados, permissões de operação e invariantes de estoque."""

from enum import StrEnum

from raizes.domain.identity import Principal, PrincipalKind, Role


class Channel(StrEnum):
    APP = "APP"
    TOTEM = "TOTEM"
    BALCAO = "BALCAO"
    PICKUP = "PICKUP"
    WEB = "WEB"


class OrderStatus(StrEnum):
    WAITING = "AGUARDANDO_PAGAMENTO"
    PAID = "PAGAMENTO_APROVADO"
    PREPARING = "EM_PREPARO"
    READY = "PRONTO"
    DELIVERED = "ENTREGUE"
    CANCELED = "CANCELADO"


class AttemptStatus(StrEnum):
    PENDING = "PENDING"
    TECHNICAL_FAILURE = "TECHNICAL_FAILURE"
    APPROVED = "APPROVED"
    DECLINED = "DECLINED"
    NOT_PROCESSED = "NOT_PROCESSED"


OPEN_ATTEMPTS = (AttemptStatus.PENDING, AttemptStatus.TECHNICAL_FAILURE)
KITCHEN_QUEUE = (OrderStatus.PAID, OrderStatus.PREPARING, OrderStatus.READY)
OPERATIONAL_TRANSITIONS = {
    OrderStatus.PREPARING: (OrderStatus.PAID, Role.KITCHEN),
    OrderStatus.READY: (OrderStatus.PREPARING, Role.KITCHEN),
    OrderStatus.DELIVERED: (OrderStatus.READY, Role.ATTENDANT),
}


def permitted_channels(actor: Principal) -> set[Channel]:
    if actor.kind == PrincipalKind.DEVICE:
        return {Channel.TOTEM}
    if actor.role == Role.ATTENDANT:
        return {Channel.BALCAO}
    if actor.role == Role.CUSTOMER:
        return {Channel.APP, Channel.WEB, Channel.PICKUP}
    return set()


def available(on_hand: int, reserved: int) -> int:
    return on_hand - reserved
