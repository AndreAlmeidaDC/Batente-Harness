# TRACE: 008-alta-coesao-baixo-acoplamento | Engine DuckDB read-only do ToolBus (ferramenta ''analise_sql''). | sha256:25b420cd
"""Engine DuckDB read-only do ToolBus (ferramenta ``analise_sql``).

Mantém uma conexão DuckDB em memória POR TENANT (isolamento T135): tabelas
registradas num tenant nunca aparecem para outro. Tabelas são registradas
por um pipeline de ingestão (CSV/Parquet/Excel) ou por snapshots. Toda
consulta é validada como somente leitura antes de executar — comandos de
escrita são rejeitados em código, nunca por convenção. Nome de tabela e
caminho de arquivo são validados/escapados antes de virar SQL.
"""

from __future__ import annotations

import logging
import re
import threading

import duckdb

from ferramentas.sql_seguro import validar_identificador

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

# Item 27: o flag enable_external_access não pode ser desligado nesta
# conexão (as views de registrar_arquivo leem arquivos em cada consulta e o
# DuckDB não deixa reabilitar o flag em execução) — então as funções que
# abrem caminho no disco são recusadas aqui, junto com sentenças extras.
FUNCOES_DE_ARQUIVO = (
    "csv_scan",
    "delta_scan",
    "glob",
    "iceberg_scan",
    "json_scan",
    "parquet_scan",
    "postgres_scan",
    "read_blob",
    "read_csv",
    "read_csv_auto",
    "read_json",
    "read_json_auto",
    "read_parquet",
    "read_text",
    "sqlite_scan",
    "st_read",
)
_PADRAO_FUNCAO_ARQUIVO = re.compile(
    r"\b(?:" + "|".join(re.escape(f) for f in FUNCOES_DE_ARQUIVO) + r")\s*\(",
    re.IGNORECASE,
)
_PADRAO_ARQUIVO_LITERAL = re.compile(r"\bfrom\s+['\"]", re.IGNORECASE)

_TENANT_PADRAO = "default"
_CONEXOES: dict[str, duckdb.DuckDBPyConnection] = {}
_TRAVA_CONEXOES = threading.Lock()


class SqlSomenteLeitura(Exception):
    """Consulta tenta modificar dados (não permitido no sandbox)."""


def conexao(tenant_id: str | None = None):
    """Retorna a conexão DuckDB em memória do tenant (lazy, uma por tenant).

    Args:
        tenant_id: escopo do tenant; ausente usa o tenant ``default``.

    Returns:
        Conexão exclusiva do escopo — tabelas de um tenant não vazam para outro.
    """
    chave = str(tenant_id or _TENANT_PADRAO)
    existente = _CONEXOES.get(chave)
    if existente is not None:
        return existente
    with _TRAVA_CONEXOES:
        existente = _CONEXOES.get(chave)
        if existente is None:
            existente = duckdb.connect()
            _CONEXOES[chave] = existente
        return existente


def listar_tabelas(tenant_id: str | None = None) -> list[str]:
    """Lista as tabelas registradas no escopo do tenant."""
    cursor = conexao(tenant_id).cursor()
    resultado = cursor.execute(
        "SELECT table_name FROM information_schema.tables WHERE table_schema = 'main' ORDER BY table_name"
    ).fetchall()
    return [linha[0] for linha in resultado]


def registrar_arquivo(*, caminho: str, nome_tabela: str, tenant_id: str | None = None) -> str:
    """Registra um arquivo CSV/Parquet/JSON como tabela do tenant.

    Usa *view* (leitura lazy) sobre o arquivo, sem copiar dados. O nome da
    tabela precisa ser um identificador válido e o caminho é escapado para
    SQL (T135 — injeção por nome/caminho de entrada).

    Args:
        caminho: arquivo de dados (CSV/TSV/Parquet/JSON).
        nome_tabela: identificador da view (``[A-Za-z_][A-Za-z0-9_]*``).
        tenant_id: escopo que enxerga a tabela.

    Returns:
        Nome da tabela registrada.

    Raises:
        ValueError: nome de tabela inválido ou extensão não suportada.
    """
    validar_identificador(nome_tabela)
    caminho = caminho.strip().strip('"').strip("'")
    caminho_sql = caminho.replace("'", "''")
    extensao = caminho.rsplit(".", 1)[-1].lower() if "." in caminho else ""
    if extensao in ("csv", "tsv"):
        separador = "\t" if extensao == "tsv" else ","
        sql = (
            f"CREATE OR REPLACE VIEW {nome_tabela} AS SELECT * "
            f"FROM read_csv('{caminho_sql}', sep='{separador}', header=true)"
        )
    elif extensao == "parquet":
        sql = f"CREATE OR REPLACE VIEW {nome_tabela} AS SELECT * FROM read_parquet('{caminho_sql}')"
    elif extensao == "json":
        sql = (
            f"CREATE OR REPLACE VIEW {nome_tabela} AS SELECT * FROM read_json_auto('{caminho_sql}')"
        )
    else:
        raise ValueError(f"Extensão não suportada: {extensao or 'desconhecida'}")
    conexao(tenant_id).execute(sql)
    logger.info(
        "Tabela %s registrada (tenant=%s) a partir de %s",
        nome_tabela,
        tenant_id or _TENANT_PADRAO,
        caminho,
    )
    return nome_tabela


def _eh_somente_leitura(consulta: str) -> bool:
    primeira_palavra = (
        re.split(r"\s+", consulta.strip(), maxsplit=1)[0].upper() if consulta.strip() else ""
    )
    return primeira_palavra in COMANDOS_SOMENTE_LEITURA


def _sem_sentencas_extras(consulta: str) -> bool:
    """False quando há ``;`` fora de string/comentário (multi-sentença)."""
    fora: list[str] = []
    aspas: str | None = None
    indice, total = 0, len(consulta)
    while indice < total:
        char = consulta[indice]
        if aspas is not None:
            if char == aspas and consulta[indice + 1 : indice + 2] == aspas:
                indice += 2
                continue
            if char == aspas:
                aspas = None
            indice += 1
            continue
        if char in ("'", '"'):
            aspas = char
            indice += 1
            continue
        if char == "-" and consulta[indice + 1 : indice + 2] == "-":
            fim = consulta.find("\n", indice)
            indice = total if fim == -1 else fim + 1
            continue
        if char == "/" and consulta[indice + 1 : indice + 2] == "*":
            fim = consulta.find("*/", indice + 2)
            indice = total if fim == -1 else fim + 2
            continue
        fora.append(char)
        indice += 1
    return ";" not in "".join(fora).rstrip().rstrip(";")


def _ler_arquivo_via_sql(consulta: str) -> str | None:
    """Detecta leitura de arquivo no corpo da consulta (função ou literal)."""
    funcao = _PADRAO_FUNCAO_ARQUIVO.search(consulta)
    if funcao:
        return funcao.group(0).strip()
    if _PADRAO_ARQUIVO_LITERAL.search(consulta):
        return "FROM '<arquivo>'"
    return None


def executar_sql(consulta: str, limite: int = 100, tenant_id: str | None = None) -> dict:
    """Executa uma consulta read-only e devolve colunas + linhas.

    Args:
        consulta: SQL de leitura (SELECT/WITH/EXPLAIN/SHOW/DESCRIBE/...).
        limite: quantidade máxima de linhas retornadas ao agente.
        tenant_id: escopo de conexão (isolamento por tenant).

    Returns:
        Dict com ``colunas``, ``linhas``, ``total`` e ``truncado``.
    """
    if not consulta.strip():
        return {
            "colunas": [],
            "linhas": [],
            "total": 0,
            "truncado": False,
            "erro": "Consulta vazia.",
        }
    if not _eh_somente_leitura(consulta):
        raise SqlSomenteLeitura("Somente leitura é permitida (SELECT/WITH/EXPLAIN/SHOW/DESCRIBE).")
    if not _sem_sentencas_extras(consulta):
        raise SqlSomenteLeitura("Múltiplas sentenças não são permitidas (;).")
    arquivo = _ler_arquivo_via_sql(consulta)
    if arquivo:
        raise SqlSomenteLeitura(
            f"Leitura de arquivo via SQL não permitida ({arquivo}): registre o arquivo "
            "com registrar_arquivo e consulte a tabela resultante."
        )
    cursor = conexao(tenant_id).cursor()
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
