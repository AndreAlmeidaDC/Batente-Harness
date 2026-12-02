# TRACE: 008-alta-coesao-baixo-acoplamento | Tool: preparar_dados — gera resumo natural para o agente LLM. | sha256:cfaa6b4a
"""Tool: preparar_dados — gera resumo natural para o agente LLM."""

from __future__ import annotations

import logging
from typing import Any

import duckdb

from plugin.nativos.data_scientist.tratamento.preparador import PreparadorDados

logger = logging.getLogger(__name__)


def preparar_dados(
    nome_tabela: str,
    conexao: duckdb.DuckDBPyConnection | None = None,
    **kwargs: Any,
) -> dict[str, Any]:
    """Gera resumo natural de uma tabela para o agente LLM.

    Args:
        nome_tabela: Tabela a resumir.
        conexao: Conexão DuckDB.

    Returns:
        Dict com resumo textual e metadados.
    """
    if conexao is None:
        return {"sucesso": False, "erro": "Conexão DuckDB obrigatória"}

    preparador = PreparadorDados()

    try:
        resultado = preparador.resumir_tabela(nome_tabela, conexao)
        return {"sucesso": True, **resultado}
    except Exception as e:
        return {"sucesso": False, "erro": str(e)}
