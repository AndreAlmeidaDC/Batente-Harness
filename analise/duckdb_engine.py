# TRACE: 008-alta-coesao-baixo-acoplamento | Engine DuckDB embedded para analise de dados. | sha256:cd2b7420
"""Engine DuckDB embedded para analise de dados.

Feature 003 - Motor de Agentes (Fase 2, T020).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any


class DuckDBEngine:
    """Engine embedded do DuckDB para consultas analiticas."""

    def __init__(self, storage_dir: str | Path | None = None) -> None:
        self.storage_dir = Path(storage_dir or "data/duckdb")
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self._conexao: Any = None

    def conectar(self) -> Any:
        """Abre (ou cria) a conexao DuckDB."""
        try:
            import duckdb  # type: ignore
        except ModuleNotFoundError as exc:
            raise ModuleNotFoundError(
                "duckdb nao instalado. Adicione 'duckdb' ao pyproject.toml."
            ) from exc
        if self._conexao is None:
            self._conexao = duckdb.connect(str(self.storage_dir / "analise.duckdb"))
        return self._conexao

    def executar(self, sql: str, parametros: dict | None = None) -> Any:
        """Executa uma consulta SQL (read-only por default no sandbox)."""
        conn = self.conectar()
        if parametros:
            return conn.execute(sql, parametros)
        return conn.execute(sql)

    def fechar(self) -> None:
        """Fecha a conexao se aberta."""
        if self._conexao is not None:
            self._conexao.close()
            self._conexao = None


__all__ = ["DuckDBEngine"]
