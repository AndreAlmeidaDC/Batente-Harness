# TRACE: 008-alta-coesao-baixo-acoplamento | Item 27: o SQL do ToolBus não lê arquivos do disco nem executa 2 sentenças. | sha256:f2678811
"""Item 27: o SQL do ToolBus não lê arquivos do disco nem executa 2 sentenças.

O DuckDB executa múltiplas sentenças num único ``execute`` (verificado) e
leitura de arquivo é o vetor que o ``enable_external_access`` cobriria — como
a conexão do tenant serve views sobre arquivos, o bloqueio é feito na
validação da consulta.
"""

import pytest

from ferramentas.duckdb_engine import (
    SqlSomenteLeitura,
    executar_sql,
    registrar_arquivo,
)


@pytest.mark.parametrize(
    "consulta",
    [
        "SELECT * FROM read_csv_auto('/etc/hosts')",
        "SELECT * FROM read_text('/etc/passwd')",
        "SELECT * FROM read_parquet('/var/lib/x.parquet')",
        "SELECT glob('/etc/*')",
        "SELECT * FROM '/tmp/dados.csv'",
        "WITH t AS (SELECT * FROM read_json('/var/log/x.json')) SELECT * FROM t",
    ],
)
def test_leitura_de_arquivo_via_sql_e_bloqueada(consulta):
    with pytest.raises(SqlSomenteLeitura, match="arquivo"):
        executar_sql(consulta)


@pytest.mark.parametrize(
    "consulta",
    [
        "SELECT 1; DROP TABLE alvo",
        "SELECT 1; SELECT 2",
        "SELECT 1 -- x\n; DELETE FROM alvo",
    ],
)
def test_multiplas_sentencas_sao_bloqueadas(consulta):
    with pytest.raises(SqlSomenteLeitura, match="senten"):
        executar_sql(consulta)


def test_sentenca_unica_com_ponto_e_virgula_final_passa():
    resultado = executar_sql("SELECT 1 AS x;")
    assert resultado["linhas"] == [{"x": 1}]


def test_ponto_e_virgula_dentro_de_string_e_permitido():
    resultado = executar_sql("SELECT ';' AS x, 'a;b' AS y")
    assert resultado["linhas"] == [{"x": ";", "y": "a;b"}]


def test_consulta_normal_continua_funcionando():
    resultado = executar_sql("SELECT 1 AS n, 'texto' AS t")
    assert resultado["linhas"] == [{"n": 1, "t": "texto"}]
    assert resultado["truncado"] is False


def test_registrar_arquivo_recusa_nome_malicioso(tmp_path):
    arquivo = tmp_path / "dados.csv"
    arquivo.write_text("a,b\n1,2\n")
    with pytest.raises(ValueError, match="inválido"):
        registrar_arquivo(caminho=str(arquivo), nome_tabela="t; DROP TABLE x")
