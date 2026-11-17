# TRACE: 008-alta-coesao-baixo-acoplamento | Snapshot read-only do Postgres → Parquet. | sha256:057daf7a
"""Snapshot read-only do Postgres → Parquet.

Feature 003 - Motor de Agentes (Fase 2, T022).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any


def criar_snapshot(engine: Any, destino: str | Path, consulta: str) -> Path:
    """Gera um snapshot Parquet de uma consulta SQL do Postgres.

    Retorna o caminho do arquivo Parquet gerado.
    """
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)

    df = engine.executar(consulta).fetchdf()
    df.to_parquet(destino, index=False)
    return destino


__all__ = ["criar_snapshot"]
