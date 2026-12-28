"""Administração do catálogo e operações locais de estoque."""

from uuid import uuid4

from raizes.application.errors import conflict, not_found
from raizes.application.operations import remember, require_resource
from raizes.domain.commerce import available
from raizes.infrastructure.commerce_models import MovementRow, ProductRow
from raizes.infrastructure.models import UnitRow

MAX_STOCK_BALANCE = 2_147_483_647


def unit_view(row):
    return {
        "id": str(row.id),
        "nome": row.name,
        "regiao": row.region,
        "ativo": row.active,
    }


def product_view(row):
    return {"id": str(row.id), "sku": row.sku, "nome": row.name, "ativo": row.active}


def offer_view(offer, product, stock):
    return {
        "produtoId": str(product.id),
        "nome": product.name,
        "preco": f"{offer.unit_price:.2f}",
        "disponivel": offer.active
        and product.active
        and available(stock.on_hand, stock.reserved) > 0,
    }


def stock_view(stock):
    return {
        "produtoId": str(stock.product_id),
        "saldoFisico": stock.on_hand,
        "reservado": stock.reserved,
        "disponivel": available(stock.on_hand, stock.reserved),
    }


def movement_view(row):
    return {
        "id": str(row.id),
        "produtoId": str(row.product_id),
        "tipo": row.kind,
        "quantidade": row.quantity,
        "pedidoId": str(row.order_id) if row.order_id else None,
        "motivo": row.reason,
        "ocorreuEm": row.created_at.isoformat(),
    }


def active_unit(store, unit_id, *, share=False):
    unit = require_resource(store.unit(unit_id, share=share))
    if not unit.active:
        raise not_found()
    return unit


def write_unit(op, name, region, active, unit_id=None):
    if unit_id is None:
        row = UnitRow(id=uuid4(), name=name, region=region, active=active)
        op.store.add(row)
        op.store.flush()
    else:
        row = require_resource(op.store.unit(unit_id, lock=True))
        row.name, row.region, row.active = name, region, active
    op.audit("SALVAR_UNIDADE", "UNIDADE", row.id, row.id)
    body = unit_view(row)
    op.store.commit()
    return body


def create_product(op, sku, name, active):
    row = ProductRow(id=uuid4(), sku=sku, name=name, active=active)
    op.store.create_product(row)
    op.audit("CRIAR_PRODUTO", "PRODUTO", row.id)
    body = product_view(row)
    op.store.commit()
    return body


def update_product(op, product_id, name, active):
    row = require_resource(op.store.product(product_id, lock=True))
    row.name, row.active = name, active
    op.audit("ATUALIZAR_PRODUTO", "PRODUTO", row.id)
    body = product_view(row)
    op.store.commit()
    return body


def write_offer(op, unit_id, product_id, price, active):
    op.require_unit_scope(unit_id)
    unit = require_resource(op.store.unit(unit_id, share=True))
    product = require_resource(op.store.product(product_id, share=True))
    op.store.upsert_offer(unit_id, product_id, price, active)
    offer = op.store.offer(unit_id, product_id)
    stock = op.store.stock(unit_id, product_id)
    body = offer_view(offer, product, stock) | {"ativo": active}
    body["disponivel"] = unit.active and body["disponivel"]
    op.audit("SALVAR_OFERTA", "OFERTA", product_id, unit_id)
    op.store.commit()
    return body


def adjust_stock(op, unit_id, product_id, kind, quantity, reason, key):
    op.require_unit_scope(unit_id)
    require_resource(op.store.unit(unit_id, share=True))
    record = op.idempotency(
        "stock_adjust", key, [str(unit_id), str(product_id), kind, quantity, reason]
    )
    if record.response_body is not None:
        return record.response_body
    stock = require_resource(op.store.stock(unit_id, product_id, lock=True))
    incoming = kind == "ENTRADA"
    if incoming and stock.on_hand + quantity > MAX_STOCK_BALANCE:
        raise conflict(
            "LIMITE_DE_ESTOQUE", "A entrada ultrapassaria o limite do saldo físico."
        )
    if not incoming and quantity > available(stock.on_hand, stock.reserved):
        raise conflict(
            "ESTOQUE_INSUFICIENTE", "O ajuste comprometeria o estoque disponível."
        )
    stock.on_hand += quantity if incoming else -quantity
    movement = MovementRow(
        id=uuid4(),
        unit_id=unit_id,
        product_id=product_id,
        actor_id=op.actor.id,
        kind="ADJUST_IN" if incoming else "ADJUST_OUT",
        quantity=quantity,
        reason=reason,
    )
    op.store.add(movement)
    op.store.flush()
    record.movement_id = movement.id
    op.audit("AJUSTAR_ESTOQUE", "MOVIMENTO", movement.id, unit_id)
    body = remember(
        record,
        movement_view(movement)
        | {
            "tipo": kind,
            "disponivel": available(stock.on_hand, stock.reserved),
        },
    )
    op.store.commit()
    return body
