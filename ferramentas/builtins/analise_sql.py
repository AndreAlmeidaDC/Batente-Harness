# TRACE: 008-alta-coesao-baixo-acoplamento | Tool built-in: analise_sql - DuckDB read-only | sha256:4138d6d8
"""Tool built-in: analise_sql - Executa consultas SQL somente leitura no DuckDB."""

from __future__ import annotations

from pydantic import BaseModel, Field

from ferramentas.toolbus import registrar_tool


class AnaliseSqlSchema(BaseModel):
    consulta: str = Field(description="SQL de leitura (SELECT/WITH/EXPLAIN/SHOW/DESCRIBE)")
    limite: int = Field(default=100, ge=1, le=500, description="Máximo de linhas retornadas")


@registrar_tool(
    nome="analise_sql",
    descricao="Executa consultas SQL somente leitura sobre as bases de dados do tenant (DuckDB).",
    esquema=AnaliseSqlSchema,
    categoria="dados",
    requer_aprovacao=False,
)
def analise_sql(consulta: str, limite: int = 100, ctx: dict | None = None):
    from ferramentas.duckdb_engine import SqlSomenteLeitura, executar_sql, listar_tabelas

    if consulta.strip().upper().startswith("SHOW TABLES"):
        return {"tabelas": listar_tabelas()}
    try:
        return executar_sql(consulta, limite=limite)
    except SqlSomenteLeitura as exc:
        return {"erro": str(exc)}
