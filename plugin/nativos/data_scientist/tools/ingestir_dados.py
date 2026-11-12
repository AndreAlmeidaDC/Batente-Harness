# TRACE: 008-alta-coesao-baixo-acoplamento | Tool: ingestir_dados — importa CSV/Parquet/JSON para DuckDB. | sha256:f421f81a
"""Tool: ingestir_dados — importa CSV/Parquet/JSON para DuckDB."""

from __future__ import annotations

import json
import logging
import os
import tempfile
from typing import Any

import duckdb

from ferramentas.sql_seguro import citar, validar_identificador

logger = logging.getLogger(__name__)

EXTENSOES_PERMITIDAS = {".csv", ".parquet", ".json", ".jsonl"}
MAX_TAMANHO_MB = 500


def ingestir_dados(
    caminho_arquivo: str,
    nome_tabela: str | None = None,
    conexao: duckdb.DuckDBPyConnection | None = None,
    **kwargs: Any,
) -> dict[str, Any]:
    """Importa um arquivo CSV/Parquet/JSON para uma tabela DuckDB.

    Args:
        caminho_arquivo: Caminho do arquivo a importar.
        nome_tabela: Nome da tabela (None = usar nome do arquivo).
        conexao: Conexão DuckDB (None = in-memory).

    Returns:
        Dict com status da importação.
    """
    if not os.path.exists(caminho_arquivo):
        return {"sucesso": False, "erro": f"Arquivo não encontrado: {caminho_arquivo}"}

    _, ext = os.path.splitext(caminho_arquivo)
    if ext.lower() not in EXTENSOES_PERMITIDAS:
        return {
            "sucesso": False,
            "erro": f"Extensão '{ext}' não suportada. Use: {', '.join(EXTENSOES_PERMITIDAS)}",
        }

    tamanho_mb = os.path.getsize(caminho_arquivo) / (1024 * 1024)
    if tamanho_mb > MAX_TAMANHO_MB:
        return {
            "sucesso": False,
            "erro": f"Arquivo muito grande ({tamanho_mb:.1f}MB). Máximo: {MAX_TAMANHO_MB}MB",
        }

    if conexao is None:
        conexao = duckdb.connect()

    if nome_tabela is None:
        nome_tabela = os.path.splitext(os.path.basename(caminho_arquivo))[0]

    try:
        ext = ext.lower()
        # Item 27: nome validado (recusa SQL em interpolação) e o caminho do
        # arquivo entra como parâmetro (?), não como literal em f-string.
        nome_tabela = validar_identificador(nome_tabela)
        tabela = citar(nome_tabela)
        if ext == ".csv":
            conexao.execute(
                f"CREATE TABLE {tabela} AS SELECT * FROM read_csv_auto(?)",
                [caminho_arquivo],
            )
        elif ext == ".parquet":
            conexao.execute(
                f"CREATE TABLE {tabela} AS SELECT * FROM read_parquet(?)",
                [caminho_arquivo],
            )
        elif ext in (".json", ".jsonl"):
            conexao.execute(
                f"CREATE TABLE {tabela} AS SELECT * FROM read_json_auto(?)",
                [caminho_arquivo],
            )

        total = conexao.execute(f"SELECT COUNT(*) FROM {tabela}").fetchone()[0]
        colunas = conexao.execute(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_schema = 'main' AND table_name = ?",
            [nome_tabela],
        ).fetchall()

        return {
            "sucesso": True,
            "tabela": nome_tabela,
            "total_linhas": total,
            "total_colunas": len(colunas),
            "colunas": [c[0] for c in colunas],
            "formato": ext,
        }

    except Exception as e:
        return {"sucesso": False, "erro": str(e)}
