# TRACE: 008-alta-coesao-baixo-acoplamento | Checkpointer Django para LangGraph | sha256:0eefa6e2
"""Checkpointer durável do LangGraph.

Produz o checkpointer adequado ao ambiente: Postgres em produção
(`langgraph-checkpoint-postgres`) e SQLite local em desenvolvimento,
permitindo replay, time-travel e retomada pós-crash por `thread_id`
(= session_id). O objeto é um singleton por processo.
"""

from __future__ import annotations

import logging
from pathlib import Path

from django.conf import settings

logger = logging.getLogger(__name__)

_CACHE: dict[str, object] = {}


def _dsn_da_config(database_config: dict) -> str | None:
    """Constrói o DSN postgres a partir da configuração do Django, se aplicável."""
    engine = database_config.get("ENGINE", "")
    if "postgres" not in engine:
        return None
    host = database_config.get("HOST") or "localhost"
    port = database_config.get("PORT") or "5432"
    nome = database_config.get("NAME") or ""
    usuario = database_config.get("USER") or ""
    senha = database_config.get("PASSWORD") or ""
    return f"postgresql://{usuario}:{senha}@{host}:{port}/{nome}"


def _criar_postgres(dsn: str):
    """Cria o checkpointer Postgres com setup das tabelas."""
    import psycopg

    from langgraph.checkpoint.postgres import PostgresSaver

    conexao = psycopg.connect(dsn)
    saver = PostgresSaver(conexao)
    saver.setup()
    return saver


def _criar_sqlite():
    """Cria o checkpointer SQLite local para desenvolvimento/testes."""
    import sqlite3

    from langgraph.checkpoint.sqlite import SqliteSaver

    caminho = Path(
        getattr(settings, "LANGGRAPH_CHECKPOINTER_SQLITE", None)
        or (Path(settings.BASE_DIR) / "data" / "langgraph.sqlite3")
    )
    caminho.parent.mkdir(parents=True, exist_ok=True)
    conexao = sqlite3.connect(str(caminho), check_same_thread=False)
    saver = SqliteSaver(conexao)
    saver.setup()
    return saver


def obter_checkpointer():
    """Retorna o checkpointer singleton do processo."""
    if "checkpointer" in _CACHE:
        return _CACHE["checkpointer"]

    dsn = _dsn_da_config(settings.DATABASES["default"])
    try:
        checkpointer = _criar_postgres(dsn) if dsn else _criar_sqlite()
    except Exception as exc:  # noqa: BLE001
        logger.warning("Falha ao criar checkpointer Postgres; usando SQLite: %s", exc)
        checkpointer = _criar_sqlite()

    _CACHE["checkpointer"] = checkpointer
    return checkpointer


def configuracao_thread(sessao_id: str) -> dict:
    """Configuração do LangGraph apontando para o thread da sessão."""
    return {"configurable": {"thread_id": sessao_id}}
