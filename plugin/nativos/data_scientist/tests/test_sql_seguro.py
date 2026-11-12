# TRACE: 008-alta-coesao-baixo-acoplamento | Item 27: identificadores SQL validados e citados no DuckDB. | sha256:829a2bd6
"""Item 27: identificadores SQL validados e citados no DuckDB.

Nomes de tabela/coluna vindo do usuário/CSV/LLM não podem entrar em SQL por
interpolação — no DuckDB o próprio SQL lê arquivos do disco do servidor.
"""

import duckdb
import pytest

from ferramentas.sql_seguro import citar, validar_identificador

MALICIOSOS = [
    "t; DROP TABLE x",
    "clientes; DELETE FROM t",
    'tabela" or 1=1--',
    "1tabela",
    "nome com espaço",
    "",
    "a" * 300,
    "tabela-v2",
    "a; b",
]


@pytest.mark.parametrize("nome", MALICIOSOS, ids=range(len(MALICIOSOS)))
def test_identificador_malicioso_e_recusado(nome):
    with pytest.raises(ValueError, match="inválido"):
        validar_identificador(nome)


@pytest.mark.parametrize("nome", ["clientes", "_tmp", "dados_2024", "A1"])
def test_identificador_legitimo_passa(nome):
    assert validar_identificador(nome) == nome


def test_citar_envolve_em_aspas_duplas():
    assert citar("clientes") == '"clientes"'
    with pytest.raises(ValueError, match="inválido"):
        citar("x; DROP")


def test_cleaner_recusa_tabela_maliciosa():
    from plugin.nativos.data_scientist.tratamento.cleaner import DataCleaner

    conn = duckdb.connect()
    conn.execute("CREATE TABLE clientes AS SELECT 1 AS id")
    with pytest.raises(ValueError, match="inválido"):
        DataCleaner().limpar("t; DROP TABLE clientes", conn)
    assert conn.execute("SELECT COUNT(*) FROM clientes").fetchone()[0] == 1


def test_anonymizer_recusa_tabela_maliciosa():
    from plugin.nativos.data_scientist.tratamento.anonymizer import DataAnonymizer

    conn = duckdb.connect()
    conn.execute("CREATE TABLE clientes AS SELECT '123.456.789-00' AS cpf")
    with pytest.raises(ValueError, match="inválido"):
        DataAnonymizer().anonimizar("clientes WHERE 1=1; DROP TABLE clientes", conn)
    assert conn.execute("SELECT COUNT(*) FROM clientes").fetchone()[0] == 1


def test_profiler_e_preparador_recusam_tabela_maliciosa():
    from plugin.nativos.data_scientist.tratamento.preparador import PreparadorDados
    from plugin.nativos.data_scientist.tratamento.profiler import DataProfiler

    conn = duckdb.connect()
    conn.execute("CREATE TABLE clientes AS SELECT 1 AS id")
    with pytest.raises(ValueError, match="inválido"):
        DataProfiler().perfilar("clientes; DROP TABLE clientes", conn)
    with pytest.raises(ValueError, match="inválido"):
        PreparadorDados().resumir_tabela("clientes; DROP TABLE clientes", conn)


def test_ingestir_recusa_nome_de_tabela_malicioso(tmp_path):
    from plugin.nativos.data_scientist.tools.ingestir_dados import ingestir_dados

    arquivo = tmp_path / "dados.csv"
    arquivo.write_text("a,b\n1,2\n")
    resultado = ingestir_dados(str(arquivo), nome_tabela="t; DROP TABLE x")
    assert resultado["sucesso"] is False
    assert "inválido" in resultado["erro"]


def test_leitura_de_arquivo_bloqueada_sem_acesso_externo():
    """enable_external_access=false (startup) impede read_csv/read_parquet."""
    conn = duckdb.connect(config={"enable_external_access": False})
    with pytest.raises(Exception, match="Permission"):
        conn.execute("SELECT * FROM read_csv_auto('/etc/hosts')")
