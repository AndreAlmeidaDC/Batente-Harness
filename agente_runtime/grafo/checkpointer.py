# TRACE: 008-alta-coesao-baixo-acoplamento | Checkpointer Django para LangGraph | sha256:b694c107
# TRACE: 008-alta-coesao-baixo-acoplamento | Checkpointer PostgreSQL para LangGraph | sha256:pendente
"""Checkpointer durável do LangGraph exclusivamente PostgreSQL.

Produz o checkpointer Postgres (`langgraph-checkpoint-postgres`) permitindo
replay, time-travel e retomada pós-crash por `thread_id` (= session_id).
SQLite foi abolido: não existe fallback para arquivo local.
"""

from __future__ import annotations

import logging

import psycopg
from django.conf import settings
from langgraph.checkpoint.postgres import PostgresSaver

logger = logging.getLogger(__name__)

_CACHE: dict[str, object] = {}


def _dsn_da_config(database_config: dict) -> str | None:
    """Constrói o DSN postgres a partir da configuração do Django."""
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
    """Cria o checkpointer Postgres com setup das tabelas.

    A conexão abre com ``autocommit=True`` para que o
    ``PostgresSaver.setup()`` possa executar ``CREATE INDEX`` (incluindo
    índices que o LangGraph emite) fora de um bloco de transação, evitando
    ``ActiveSqlTransaction: CREATE INDEX CONCURRENTLY cannot run inside a
    transaction block``.
    """
    conexao = psycopg.connect(dsn, autocommit=True)
    saver = PostgresSaver(conexao)
    saver.setup()
    return saver


def obter_checkpointer():
    """Retorna o checkpointer singleton do processo.

    Usa exclusivamente PostgreSQL.
    """
    if "checkpointer" in _CACHE:
        return _CACHE["checkpointer"]

    dsn = _dsn_da_config(settings.DATABASES["default"])
    if not dsn:
        raise RuntimeError(
            "DATABASES['default'] não está configurado para PostgreSQL. "
            "O checkpointer do LangGraph requer Postgres em produção."
        )

    checkpointer = _criar_postgres(dsn)
    _CACHE["checkpointer"] = checkpointer
    return checkpointer


def configuracao_thread(sessao_id: str) -> dict:
    """Configuração do LangGraph apontando para o thread da sessão."""
    return {"configurable": {"thread_id": sessao_id}}
