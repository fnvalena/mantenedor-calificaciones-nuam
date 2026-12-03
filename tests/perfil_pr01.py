"""Complemento opcional para medir PR-01 tras abrir la conexión real a MongoDB."""

import pytest

from cargas import repositorio_mongo


@pytest.fixture(autouse=True)
def cliente_ya_conectado(flujo):
    repositorio_mongo.coleccion().database.client.admin.command("ping")
