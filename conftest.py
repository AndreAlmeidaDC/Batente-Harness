"""Configuração pytest do projeto."""

import pytest
from django.test import override_settings


@pytest.fixture(autouse=True)
def checkpointer_temporario(tmp_path):
    """Isola o checkpointer do LangGraph em um arquivo SQLite por teste."""
    from agente_runtime.grafo import checkpointer

    checkpointer._CACHE.pop("checkpointer", None)
    with override_settings(
        LANGGRAPH_CHECKPOINTER_SQLITE=str(tmp_path / "langgraph.sqlite3")
    ):
        yield
        checkpointer._CACHE.pop("checkpointer", None)