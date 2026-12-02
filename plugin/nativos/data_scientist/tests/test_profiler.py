# TRACE: 008-alta-coesao-baixo-acoplamento | Testes para tratamento/profiler.py — perfil de qualidade dos dados. | sha256:8736bfa5
"""Testes para tratamento/profiler.py — perfil de qualidade dos dados."""

import duckdb
import pytest

from plugin.nativos.data_scientist.tratamento.profiler import DataProfiler


@pytest.fixture
def conexao():
    """Cria uma conexão DuckDB em memória para testes."""
    conn = duckdb.connect()
    yield conn
    conn.close()


@pytest.fixture
def perfilador():
    """Instancia o DataProfiler."""
    return DataProfiler()


@pytest.fixture
def tabela_vendas(conexao):
    """Cria tabela de vendas de exemplo para testes."""
    conexao.execute("""
        CREATE TABLE vendas AS
        SELECT * FROM (VALUES
            ('2024-01-15', 'R$ 1.234,56', '12345678901', 'Joao Silva', 'SP'),
            ('2024-01-16', 'R$ 890,00', '98765432109', 'Maria Santos', 'RJ'),
            ('2024-01-17', 'R$ 2.500,00', '11122233344', 'Pedro Costa', 'MG'),
            ('2024-01-17', 'R$ 2.500,00', '11122233344', 'Pedro Costa', 'MG'),
            ('2024-01-18', NULL, '55566677788', NULL, 'BA'),
            (NULL, 'R$ 300,00', '99988877766', 'Ana Lima', NULL)
        ) AS t(data_venda, valor, cpf_cliente, nome_cliente, estado)
    """)
    return "vendas"


@pytest.fixture
def string_clean(conexao):
    """Cria tabela com colunas limpas (sem PII)."""
    conexao.execute("""
        CREATE TABLE metricas AS
        SELECT * FROM (VALUES
            ('2024-01', 100, 50.5),
            ('2024-02', 200, 60.3),
            ('2024-03', 150, 45.8)
        ) AS t(mes, quantidade, preco_medio)
    """)
    return "metricas"


# ── Perfilamento de colunas ──────────────────────────────────────────


class TestPerfilarColunas:
    def test_retorna_colunas(self, perfilador, conexao, tabela_vendas):
        resultado = perfilador.perfilar(tabela_vendas, conexao=conexao)
        colunas = {c["nome"] for c in resultado["colunas"]}
        assert "data_venda" in colunas
        assert "valor" in colunas
        assert "cpf_cliente" in colunas

    def test_detecta_nulos(self, perfilador, conexao, tabela_vendas):
        resultado = perfilador.perfilar(tabela_vendas, conexao=conexao)
        coluna_data = next(c for c in resultado["colunas"] if c["nome"] == "data_venda")
        assert coluna_data["nulos"] == 1
        assert coluna_data["nulos_pct"] > 0

    def test_detecta_duplicatas(self, perfilador, conexao, tabela_vendas):
        resultado = perfilador.perfilar(tabela_vendas, conexao=conexao)
        assert resultado["duplicatas"] >= 1

    def test_total_linhas(self, perfilador, conexao, tabela_vendas):
        resultado = perfilador.perfilar(tabela_vendas, conexao=conexao)
        assert resultado["total_linhas"] == 6

    def test_total_colunas(self, perfilador, conexao, tabela_vendas):
        resultado = perfilador.perfilar(tabela_vendas, conexao=conexao)
        assert resultado["total_colunas"] == 5


# ── Detecção de PII ─────────────────────────────────────────────────


class TestDeteccaoPii:
    def test_detecta_cpf(self, perfilador, conexao, tabela_vendas):
        resultado = perfilador.perfilar(tabela_vendas, conexao=conexao)
        coluna_cpf = next(c for c in resultado["colunas"] if c["nome"] == "cpf_cliente")
        assert "CPF" in coluna_cpf["pii_detectado"]

    def test_coluna_nome_sem_pii_regex(self, perfilador, conexao, tabela_vendas):
        resultado = perfilador.perfilar(tabela_vendas, conexao=conexao)
        coluna_nome = next(c for c in resultado["colunas"] if c["nome"] == "nome_cliente")
        # Nomes próprios não são detectados por regex (PII nomeado requer ML)
        assert coluna_nome["pii_detectado"] == []

    def test_coluna_limpa_sem_pii(self, perfilador, conexao, string_clean):
        resultado = perfilador.perfilar(string_clean, conexao=conexao)
        for col in resultado["colunas"]:
            assert col["pii_detectado"] == []


# ── Detecção de tipo ─────────────────────────────────────────────────


class TestDeteccaoTipo:
    def test_detecta_temporal(self, perfilador, conexao, tabela_vendas):
        resultado = perfilador.perfilar(tabela_vendas, conexao=conexao)
        coluna_data = next(c for c in resultado["colunas"] if c["nome"] == "data_venda")
        assert coluna_data["tipo_detectado"] in ("DATE", "TEMPORAL")

    def test_detecta_texto(self, perfilador, conexao, tabela_vendas):
        resultado = perfilador.perfilar(tabela_vendas, conexao=conexao)
        coluna_estado = next(c for c in resultado["colunas"] if c["nome"] == "estado")
        assert coluna_estado["tipo_detectado"] in ("TEXT", "CATEGORICAL")

    def test_valores_unicos(self, perfilador, conexao, tabela_vendas):
        resultado = perfilador.perfilar(tabela_vendas, conexao=conexao)
        coluna_estado = next(c for c in resultado["colunas"] if c["nome"] == "estado")
        assert coluna_estado["valores_unicos"] > 0


# ── Score de qualidade ───────────────────────────────────────────────


class TestScoreQualidade:
    def test_score_entre_0_e_100(self, perfilador, conexao, tabela_vendas):
        resultado = perfilador.perfilar(tabela_vendas, conexao=conexao)
        assert 0 <= resultado["qualidade_geral"] <= 100

    def test_tabela_com_problemas_score_baixo(self, perfilador, conexao, tabela_vendas):
        resultado = perfilador.perfilar(tabela_vendas, conexao=conexao)
        # Tabela com nulos, duplicatas e PII → score deve ser menor que tabela limpa
        assert resultado["qualidade_geral"] < 85

    def test_tabela_limpa_score_alto(self, perfilador, conexao, string_clean):
        resultado = perfilador.perfilar(string_clean, conexao=conexao)
        assert resultado["qualidade_geral"] >= 80


# ── Problemas detectados ─────────────────────────────────────────────


class TestProblemasDetectados:
    def test_retorna_lista_problemas(self, perfilador, conexao, tabela_vendas):
        resultado = perfilador.perfilar(tabela_vendas, conexao=conexao)
        assert isinstance(resultado["problemas"], list)

    def test_problem_pii_e_critical(self, perfilador, conexao, tabela_vendas):
        resultado = perfilador.perfilar(tabela_vendas, conexao=conexao)
        pii_problems = [p for p in resultado["problemas"] if p["tipo"] == "pii"]
        assert len(pii_problems) > 0
        assert pii_problems[0]["severity"] == "CRITICAL"

    def test_problem_duplicatas(self, perfilador, conexao, tabela_vendas):
        resultado = perfilador.perfilar(tabela_vendas, conexao=conexao)
        dup_problems = [p for p in resultado["problemas"] if p["tipo"] == "duplicatas"]
        assert len(dup_problems) > 0

    def test_problem_nulos(self, perfilador, conexao, tabela_vendas):
        resultado = perfilador.perfilar(tabela_vendas, conexao=conexao)
        null_problems = [p for p in resultado["problemas"] if p["tipo"] == "nulos"]
        assert len(null_problems) > 0


# ── Tabela inexistente ──────────────────────────────────────────────


class TestTabelaInexistente:
    def test_erro_tabela_nao_existe(self, perfilador, conexao):
        with pytest.raises(ValueError, match="não encontrada"):
            perfilador.perfilar("tabela_que_nao_existe", conexao=conexao)
