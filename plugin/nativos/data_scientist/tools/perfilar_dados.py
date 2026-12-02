# TRACE: 008-alta-coesao-baixo-acoplamento | Tool: perfilar_dados — profile de qualidade de dados. | sha256:551ff945
"""Tool: perfilar_dados — profile de qualidade de dados."""

from __future__ import annotations

import logging
from typing import Any

import duckdb

from plugin.nativos.data_scientist.tratamento.profiler import DataProfiler

logger = logging.getLogger(__name__)


def perfilar_dados(
    nome_tabela: str,
    conexao: duckdb.DuckDBPyConnection | None = None,
    **kwargs: Any,
) -> dict[str, Any]:
    """Analisa a qualidade de dados de uma tabela DuckDB.

    Args:
        nome_tabela: Tabela a perfilar.
        conexao: Conexão DuckDB.

    Returns:
        Dict com análise completa (score, colunas, problemas).
    """
    if conexao is None:
        return {"sucesso": False, "erro": "Conexão DuckDB obrigatória"}

    profiler = DataProfiler()

    try:
        resultado = profiler.perfilar(nome_tabela, conexao)
        return {"sucesso": True, **resultado}
    except Exception as e:
        return {"sucesso": False, "erro": str(e)}
