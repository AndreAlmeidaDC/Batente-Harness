# TRACE: 008-alta-coesao-baixo-acoplamento | Tool: limpar_dados — limpeza (dedup, tipos, nulos). | sha256:6d820f99
"""Tool: limpar_dados — limpeza (dedup, tipos, nulos)."""

from __future__ import annotations

import logging
from typing import Any

import duckdb

from plugin.nativos.data_scientist.tratamento.cleaner import DataCleaner

logger = logging.getLogger(__name__)


def limpar_dados(
    nome_tabela: str,
    conexao: duckdb.DuckDBPyConnection | None = None,
    **kwargs: Any,
) -> dict[str, Any]:
    """Limpa uma tabela DuckDB: remove duplicatas, converte tipos, trata nulos.

    Args:
        nome_tabela: Tabela a limpar.
        conexao: Conexão DuckDB.
        **kwargs: Estratégias de tratamento (ex: {"nulos_texto": "remover"}).

    Returns:
        Dict com resultado da limpeza.
    """
    if conexao is None:
        return {"sucesso": False, "erro": "Conexão DuckDB obrigatória"}

    cleaner = DataCleaner()

    try:
        resultado = cleaner.limpar(nome_tabela, conexao, **kwargs)
        return {"sucesso": True, **resultado}
    except Exception as e:
        return {"sucesso": False, "erro": str(e)}
