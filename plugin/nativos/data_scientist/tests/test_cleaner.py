# TRACE: 008-alta-coesao-baixo-acoplamento | Testes para tratamento/cleaner.py — limpeza e normalização de dados. | sha256:9bdd2c25
"""Testes para tratamento/cleaner.py — limpeza e normalização de dados."""

import duckdb
import pytest

from plugin.nativos.data_scientist.tratamento.cleaner import DataCleaner


@pytest.fixture
def conexao():
    """Cria uma conexão DuckDB em memória para testes."""
    conn = duckdb.connect()
    yield conn
    conn.close()


@pytest.fixture
def cleaner():
    """Instancia o DataCleaner."""
    return DataCleaner()


@pytest.fixture
def tabela_suja(conexao):
    """Cria tabela com problemas típicos de PME."""
    conexao.execute("""
        CREATE TABLE vendas_raw AS
        SELECT * FROM (VALUES
            ('2024-01-15', 'R$ 1.234,56', 'SP'),
            ('2024-01-16', 'R$ 890,00', 'RJ'),
            ('2024-01-17', 'R$ 2.500,00', 'MG'),
            ('2024-01-17', 'R$ 2.500,00', 'MG'),
            ('2024-01-18', 'abc', 'BA'),
            (NULL, 'R$ 300,00', NULL)
        ) AS t(data_venda, valor, estado)
    """)
    return "vendas_raw"


# ── Remoção de duplicatas ────────────────────────────────────────────


class TestRemoverDuplicatas:
    def test_remove_duplicatas(self, cleaner, conexao, tabela_suja):
        resultado = cleaner.remover_duplicatas(tabela_suja, conexao)
        assert resultado["duplicatas_removidas"] >= 1

    def test_tabela_resultado_sem_duplicatas(self, cleaner, conexao, tabela_suja):
        cleaner.remover_duplicatas(tabela_suja, conexao)
        cursor = conexao.cursor()
        total = cursor.execute("SELECT COUNT(*) FROM vendas_raw_limpa").fetchone()[0]
        distinctos = cursor.execute(
            "SELECT COUNT(*) FROM (SELECT DISTINCT * FROM vendas_raw_limpa)"
        ).fetchone()[0]
        assert total == distinctos

    def test_nome_tabela_resultado(self, cleaner, conexao, tabela_suja):
        resultado = cleaner.remover_duplicatas(tabela_suja, conexao)
        assert resultado["tabela_resultado"] == "vendas_raw_limpa"


# ── Conversão de tipos ───────────────────────────────────────────────


class TestConverterTipos:
    def test_converte_numero_br(self, cleaner, conexao):
        conexao.execute("""
            CREATE TABLE test_br AS
            SELECT * FROM (VALUES
                ('R$ 1.234,56'),
                ('R$ 890,00'),
                ('2.500,00')
            ) AS t(valor)
        """)
        resultado = converter_tipos(cleaner, "test_br", conexao, {"valor": "NUMERIC_BR"})
        cursor = conexao.cursor()
        tipo = cursor.execute("SELECT typeof(valor) FROM test_br_limpa LIMIT 1").fetchone()[0]
        assert tipo in ("DOUBLE", "FLOAT")

    def test_converte_data_iso(self, cleaner, conexao):
        conexao.execute("""
            CREATE TABLE test_data AS
            SELECT * FROM (VALUES
                ('2024-01-15'),
                ('2024-06-30')
            ) AS t(data)
        """)
        resultado = converter_tipos(cleaner, "test_data", conexao, {"data": "DATE"})
        cursor = conexao.cursor()
        tipo = cursor.execute("SELECT typeof(data) FROM test_data_limpa LIMIT 1").fetchone()[0]
        assert "DATE" in tipo.upper()


def converter_tipos(cleaner, tabela, conn, mapeamento):
    """Helper para converter tipos."""
    return cleaner.converter_tipos(tabela, conn, mapeamento)


# ── Tratamento de nulos ──────────────────────────────────────────────


class TestTratarNulos:
    def test_preenche_nulos_numericos_com_mediana(self, cleaner, conexao):
        conexao.execute("""
            CREATE TABLE test_nulos AS
            SELECT * FROM (VALUES
                (10.0), (20.0), (30.0), (NULL), (NULL)
            ) AS t(valor)
        """)
        resultado = cleaner.tratar_nulos("test_nulos", conexao, {"valor": "mediana"})
        cursor = conexao.cursor()
        nulos = cursor.execute(
            "SELECT COUNT(*) FROM test_nulos_limpa WHERE valor IS NULL"
        ).fetchone()[0]
        assert nulos == 0

    def test_preenche_nulos_texto_NAO_INFORMADO(self, cleaner, conexao):
        conexao.execute("""
            CREATE TABLE test_nulos_texto AS
            SELECT * FROM (VALUES
                ('SP'), ('RJ'), (NULL)
            ) AS t(estado)
        """)
        resultado = cleaner.tratar_nulos("test_nulos_texto", conexao, {"estado": "constante"})
        cursor = conexao.cursor()
        nulos = cursor.execute(
            "SELECT COUNT(*) FROM test_nulos_texto_limpa WHERE estado IS NULL"
        ).fetchone()[0]
        assert nulos == 0

    def test_remove_linhas_com_nulos(self, cleaner, conexao):
        conexao.execute("""
            CREATE TABLE test_nulos_drop AS
            SELECT * FROM (VALUES
                (10.0), (20.0), (NULL)
            ) AS t(valor)
        """)
        resultado = cleaner.tratar_nulos("test_nulos_drop", conexao, {"valor": "remover"})
        cursor = conexao.cursor()
        total = cursor.execute("SELECT COUNT(*) FROM test_nulos_drop_limpa").fetchone()[0]
        assert total == 2


# ── Pipeline completo ────────────────────────────────────────────────


class TestLimparCompleto:
    def test_cria_tabela_limpa(self, cleaner, conexao, tabela_suja):
        resultado = cleaner.limpar(tabela_suja, conexao)
        cursor = conexao.cursor()
        tabelas = [r[0] for r in cursor.execute("SHOW TABLES").fetchall()]
        assert "vendas_raw_limpa" in tabelas

    def test_return_dict(self, cleaner, conexao, tabela_suja):
        resultado = cleaner.limpar(tabela_suja, conexao)
        assert "tabela_resultado" in resultado
        assert "operacoes" in resultado
        assert "linhas_origem" in resultado
        assert "linhas_resultado" in resultado

    def test_operacoes_aplicadas(self, cleaner, conexao, tabela_suja):
        resultado = cleaner.limpar(tabela_suja, conexao)
        assert len(resultado["operacoes"]) > 0

    def test_nao_modifica_tabela_original(self, cleaner, conexao, tabela_suja):
        cursor = conexao.cursor()
        total_antes = cursor.execute(f"SELECT COUNT(*) FROM {tabela_suja}").fetchone()[0]
        cleaner.limpar(tabela_suja, conexao)
        total_depois = cursor.execute(f"SELECT COUNT(*) FROM {tabela_suja}").fetchone()[0]
        assert total_antes == total_depois
