# TRACE: 008-alta-coesao-baixo-acoplamento | Ingestão de uploads (CSV/Parquet/Excel) no DuckDB. | sha256:703f653b
"""Ingestão de uploads (CSV/Parquet/Excel) no DuckDB.

Feature 003 - Motor de Agentes (Fase 2, T021).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any


def ingestar_arquivo(caminho: str | Path, tabela: str, engine: Any) -> int:
    """Ingere um arquivo (CSV/Parquet/Excel) em uma tabela DuckDB.

    Retorna o numero de linhas ingeridas.
    """
    caminho = Path(caminho)
    sufixo = caminho.suffix.lower()

    if sufixo == ".csv":
        sql = f"CREATE OR REPLACE TABLE {tabela} AS SELECT * FROM read_csv_auto('{caminho}')"
    elif sufixo == ".parquet":
        sql = f"CREATE OR REPLACE TABLE {tabela} AS SELECT * FROM read_parquet('{caminho}')"
    elif sufixo in (".xlsx", ".xls"):
        sql = f"CREATE OR REPLACE TABLE {tabela} AS SELECT * FROM read_excel('{caminho}')"
    else:
        raise ValueError(f"Formato nao suportado: {sufixo}")

    resultado = engine.executar(sql)
    return len(resultado.fetchall()) if resultado else 0


__all__ = ["ingestar_arquivo"]
