"""Execução periódica do caso de uso de reconciliação."""

import asyncio

from sqlalchemy.exc import SQLAlchemyError

from raizes.api.telemetry import logger


async def reconcile_periodically(payments, stopping: asyncio.Event, interval: int):
    while not stopping.is_set():
        try:
            await asyncio.to_thread(payments.reconcile_due)
        except SQLAlchemyError:
            logger.warning("reconciliacao_banco_indisponivel")
        except Exception:  # noqa: BLE001 - preserva a próxima varredura e omite detalhes internos dos logs.
            logger.error("reconciliacao_falhou")
        try:
            await asyncio.wait_for(stopping.wait(), timeout=interval)
        except TimeoutError:
            continue
