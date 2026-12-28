"""Identificadores determinísticos das entidades sintéticas de demonstração."""

from uuid import NAMESPACE_URL, uuid5


def demo_id(entity: str, name: str):
    return uuid5(NAMESPACE_URL, f"raizes-demo/{entity}/{name}")
