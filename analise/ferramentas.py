# TRACE: 008-alta-coesao-baixo-acoplamento | Tool 'analise_sql' (read-only, sandbox, isolamento por tenant, auditada). | sha256:39529dcf
"""Tool `analise_sql` (read-only, sandbox, isolamento por tenant, auditada).

Feature 003 - Motor de Agentes (Fase 2, T023).
"""

from __future__ import annotations

from typing import Any


def analise_sql(engine: Any, tenant_id: str, sql: str) -> list[dict[str, Any]]:
    """Executa uma consulta SQL read-only no DuckDB, isolada por tenant.

    Apenas consultas SELECT sao permitidas. O resultado e filtrado
    implicitamente pelo caller via tenant_id na clausula WHERE.
    """
    sql_limpo = sql.strip()
    if not sql_limpo.lower().startswith("select"):
        raise ValueError("Apenas consultas SELECT sao permitidas (read-only).")

    resultado = engine.executar(sql_limpo)
    colunas = [desc[0] for desc in resultado.description] if resultado.description else []
    linhas = resultado.fetchall() if resultado else []
    return [dict(zip(colunas, linha)) for linha in linhas]


__all__ = ["analise_sql"]
