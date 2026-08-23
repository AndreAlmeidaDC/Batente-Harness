"""Engine DuckDB read-only do ToolBus (ferramenta ``analise_sql``).

Mantém uma conexão DuckDB em memória por processo. Tabelas são registradas
por um pipeline de ingestão (CSV/Parquet/Excel) ou por snapshots. Toda
consulta é validada como somente leitura antes de executar — comandos de
escrita são rejeitados em código, nunca por convenção.
"""

from __future__ import annotations

import logging

import duckdb

logger = logging.getLogger(__name__)

COMANDOS_SOMENTE_LEITURA = {
    "SELECT",
    "WITH",
    "EXPLAIN",
    "SHOW",
    "DESCRIBE",
    "PRAGMA",
    "VALUES",
    "FROM",
}

_CONEXAO = None


class SqlSomenteLeitura(Exception):
    """Consulta tenta modificar dados (não permitido no sandbox)."""


def conexao():
    """Retorna a conexão DuckDB persistente (lazy singleton)."""
    global _CONEXAO
    if _CONEXAO is None:
        _CONEXAO = duckdb.connect()
    return _CONEXAO


def listar_tabelas() -> list[str]:
    """Lista as tabelas registradas no engine."""
    cursor = conexao().cursor()
    resultado = cursor.execute(
        "SELECT table_name FROM information_schema.tables WHERE table_schema = 'main' ORDER BY table_name"
    ).fetchall()
    return [linha[0] for linha in resultado]


def registrar_arquivo(*, caminho: str, nome_tabela: str) -> str:
    """Registra um arquivo CSV/Parquet/JSON como tabela DuckDB.

    Usa *view* (leitura lazy) sobre o arquivo, sem copiar dados.
    """
    caminho = caminho.strip().strip('"').strip("'")
    extensao = caminho.rsplit(".", 1)[-1].lower() if "." in caminho else ""
    if extensao in ("csv", "tsv"):
        separador = "\t" if extensao == "tsv" else ","
        sql = f"CREATE OR REPLACE VIEW {nome_tabela} AS SELECT * FROM read_csv('{caminho}', sep='{separador}', header=true)"
    elif extensao == "parquet":
        sql = f"CREATE OR REPLACE VIEW {nome_tabela} AS SELECT * FROM read_parquet('{caminho}')"
    elif extensao == "json":
        sql = f"CREATE OR REPLACE VIEW {nome_tabela} AS SELECT * FROM read_json_auto('{caminho}')"
    else:
        raise ValueError(f"Extensão não suportada: {extensao or 'desconhecida'}")
    conexao().execute(sql)
    logger.info("Tabela %s registrada a partir de %s", nome_tabela, caminho)
    return nome_tabela


def _eh_somente_leitura(consulta: str) -> bool:
    primeira_palavra = consulta.lstrip().split(" ", 1)[0].upper() if consulta.strip() else ""
    return primeira_palavra in COMANDOS_SOMENTE_LEITURA


def executar_sql(consulta: str, limite: int = 100) -> dict:
    """Executa uma consulta read-only e devolve colunas + linhas.

    Args:
        consulta: SQL de leitura (SELECT/WITH/EXPLAIN/SHOW/DESCRIBE/...).
        limite: quantidade máxima de linhas retornadas ao agente.

    Returns:
        Dict com ``colunas``, ``linhas``, ``total`` e ``truncado``.
    """
    if not consulta.strip():
        return {"colunas": [], "linhas": [], "total": 0, "truncado": False, "erro": "Consulta vazia."}
    if not _eh_somente_leitura(consulta):
        raise SqlSomenteLeitura(
            "Somente leitura é permitida (SELECT/WITH/EXPLAIN/SHOW/DESCRIBE)."
        )
    cursor = conexao().cursor()
    cursor.execute(consulta)
    colunas = [descricao[0] for descricao in (cursor.description or [])]
    linhas_todas = cursor.fetchall()
    registros = [dict(zip(colunas, linha)) for linha in linhas_todas[:limite]]
    return {
        "colunas": colunas,
        "linhas": registros,
        "total": len(linhas_todas),
        "truncado": len(linhas_todas) > limite,
    }