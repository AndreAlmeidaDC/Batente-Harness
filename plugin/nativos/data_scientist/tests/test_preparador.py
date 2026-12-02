# TRACE: 008-alta-coesao-baixo-acoplamento | Testes para tratamento/preparador.py — resumo natural para LLM. | sha256:a894d154
"""Testes para tratamento/preparador.py — resumo natural para LLM."""

import duckdb
import pytest

from plugin.nativos.data_scientist.tratamento.preparador import PreparadorDados


@pytest.fixture
def conexao():
    conn = duckdb.connect()
    yield conn
    conn.close()


@pytest.fixture
def preparador():
    return PreparadorDados()


@pytest.fixture
def tabela_vendas(conexao):
    conexao.execute("""
        CREATE TABLE vendas AS
        SELECT * FROM (VALUES
            ('2025-01-15', 150.50, 'SP', 'Electronics'),
            ('2025-01-16', 200.00, 'RJ', 'Clothing'),
            ('2025-01-17', 75.25, 'MG', 'Food'),
            ('2025-02-01', 300.00, 'SP', 'Electronics'),
            ('2025-02-02', NULL, 'RJ', 'Clothing'),
            ('2025-02-03', 120.00, NULL, 'Food')
        ) AS t(data_venda, valor, estado, categoria)
    """)
    return "vendas"


# ── Resumo de colunas ───────────────────────────────────────────────


class TestResumoColunas:
    def test_retorna_resumo(self, preparador, conexao, tabela_vendas):
        resultado = preparador.resumir_tabela(tabela_vendas, conexao)
        assert "colunas" in resultado

    def test_quantidade_colunas(self, preparador, conexao, tabela_vendas):
        resultado = preparador.resumir_tabela(tabela_vendas, conexao)
        assert len(resultado["colunas"]) == 4

    def test_info_por_coluna(self, preparador, conexao, tabela_vendas):
        resultado = preparador.resumir_tabela(tabela_vendas, conexao)
        for col_info in resultado["colunas"]:
            assert "nome" in col_info
            assert "tipo" in col_info
            assert "nulos" in col_info
            assert "valores_unicos" in col_info

    def test_resumo_categorica(self, preparador, conexao, tabela_vendas):
        resultado = preparador.resumir_tabela(tabela_vendas, conexao)
        cats = [c for c in resultado["colunas"] if c["nome"] == "estado"][0]
        assert "frequencia_top" in cats


# ── Resumo numérico ─────────────────────────────────────────────────


class TestResumoNumerico:
    def test_medias(self, preparador, conexao, tabela_vendas):
        resultado = preparador.resumir_tabela(tabela_vendas, conexao)
        vals = [c for c in resultado["colunas"] if c["nome"] == "valor"][0]
        assert "media" in vals
        assert "mediana" in vals
        assert "std" in vals
        assert "min" in vals
        assert "max" in vals

    def test_medias_ignora_nulos(self, preparador, conexao, tabela_vendas):
        resultado = preparador.resumir_tabela(tabela_vendas, conexao)
        vals = [c for c in resultado["colunas"] if c["nome"] == "valor"][0]
        assert vals["media"] > 0


# ── Resumo textual ──────────────────────────────────────────────────


class TestResumoTexto:
    def test_texto_resumo(self, preparador, conexao, tabela_vendas):
        resultado = preparador.resumir_tabela(tabela_vendas, conexao)
        assert "texto_resumo" in resultado
        assert len(resultado["texto_resumo"]) > 0

    def test_texto_menciona_tabela(self, preparador, conexao, tabela_vendas):
        resultado = preparador.resumir_tabela(tabela_vendas, conexao)
        assert "vendas" in resultado["texto_resumo"].lower()

    def test_texto_menciona_colunas(self, preparador, conexao, tabela_vendas):
        resultado = preparador.resumir_tabela(tabela_vendas, conexao)
        texto = resultado["texto_resumo"].lower()
        assert "data_venda" in texto or "valor" in texto


# ── Resumo com nulos ────────────────────────────────────────────────


class TestResumoComNulos:
    def test_identifica_nulos(self, preparador, conexao, tabela_vendas):
        resultado = preparador.resumir_tabela(tabela_vendas, conexao)
        vals = [c for c in resultado["colunas"] if c["nome"] == "valor"][0]
        assert vals["nulos"] == 1

    def test_aviso_nulos(self, preparador, conexao, tabela_vendas):
        resultado = preparador.resumir_tabela(tabela_vendas, conexao)
        assert resultado["tem_nulos"] is True


# ── Validação de retorno ────────────────────────────────────────────


class TestRetornoDict:
    def test_chaves_obrigatorias(self, preparador, conexao, tabela_vendas):
        resultado = preparador.resumir_tabela(tabela_vendas, conexao)
        assert "colunas" in resultado
        assert "texto_resumo" in resultado
        assert "tem_nulos" in resultado
        assert "total_linhas" in resultado
