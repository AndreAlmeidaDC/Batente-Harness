# TRACE: 008-alta-coesao-baixo-acoplamento | Testes para tratamento/pipeline.py — orquestração do pipeline. | sha256:aac4bb37
"""Testes para tratamento/pipeline.py — orquestração do pipeline."""

import duckdb
import pytest

from plugin.nativos.data_scientist.tratamento.pipeline import PipelineTratamento


@pytest.fixture
def conexao():
    conn = duckdb.connect()
    yield conn
    conn.close()


@pytest.fixture
def pipeline():
    return PipelineTratamento()


@pytest.fixture
def tabela_suja(conexao):
    conexao.execute("""
        CREATE TABLE vendas_raw AS
        SELECT * FROM (VALUES
            ('12345678901', '2025-01-15', '150,50', 'SP'),
            ('12345678901', '2025-01-15', '150,50', 'SP'),
            ('98765432109', '2025-01-16', '200.00', 'RJ'),
            ('11122233344', NULL, NULL, 'MG'),
            ('55566677788', '2025-02-03', '120.00', NULL)
        ) AS t(cpf, data, valor, estado)
    """)
    return "vendas_raw"


# ── Execução do pipeline ────────────────────────────────────────────


class TestExecucaoPipeline:
    def test_executa_completo(self, pipeline, conexao, tabela_suja):
        resultado = pipeline.executar(tabela_suja, conexao)
        assert resultado["sucesso"] is True

    def test_tabela_resultado_criada(self, pipeline, conexao, tabela_suja):
        pipeline.executar(tabela_suja, conexao)
        tabelas = [r[0] for r in conexao.execute("SHOW TABLES").fetchall()]
        assert "vendas_raw_limpa" in tabelas

    def test_tabela_original_preservada(self, pipeline, conexao, tabela_suja):
        pipeline.executar(tabela_suja, conexao)
        total = conexao.execute("SELECT COUNT(*) FROM vendas_raw").fetchone()[0]
        assert total == 5


class TestRetornoPipeline:
    def test_retorno_dict(self, pipeline, conexao, tabela_suja):
        resultado = pipeline.executar(tabela_suja, conexao)
        assert "sucesso" in resultado
        assert "tabela_origem" in resultado
        assert "tabela_final" in resultado


# ── Etapa: Profiling ───────────────────────────────────────────────


class TestEtapaProfiling:
    def test_profiling_executado(self, pipeline, conexao, tabela_suja):
        resultado = pipeline.executar(tabela_suja, conexao)
        etapas = {e["nome"]: e for e in resultado["etapas"]}
        assert "profiling" in etapas
        assert etapas["profiling"]["sucesso"] is True

    def test_profiling_score(self, pipeline, conexao, tabela_suja):
        resultado = pipeline.executar(tabela_suja, conexao)
        profiling = [e for e in resultado["etapas"] if e["nome"] == "profiling"][0]
        assert "score" in profiling


# ── Etapa: Limpeza ─────────────────────────────────────────────────


class TestEtapaLimpeza:
    def test_limpeza_executada(self, pipeline, conexao, tabela_suja):
        resultado = pipeline.executar(tabela_suja, conexao)
        etapas = {e["nome"]: e for e in resultado["etapas"]}
        assert "limpeza" in etapas
        assert etapas["limpeza"]["sucesso"] is True

    def test_limpeza_remove_duplicatas(self, pipeline, conexao, tabela_suja):
        resultado = pipeline.executar(tabela_suja, conexao)
        limpeza = [e for e in resultado["etapas"] if e["nome"] == "limpeza"][0]
        assert limpeza["linhas_finais"] < limpeza["linhas_originais"]


# ── Etapa: Anonimização ────────────────────────────────────────────


class TestEtapaAnonimizacao:
    def test_anonimizacao_executada(self, pipeline, conexao, tabela_suja):
        resultado = pipeline.executar(tabela_suja, conexao)
        etapas = {e["nome"]: e for e in resultado["etapas"]}
        assert "anonimizacao" in etapas
        assert etapas["anonimizacao"]["sucesso"] is True

    def test_anonimizacao_cpf(self, pipeline, conexao, tabela_suja):
        resultado = pipeline.executar(tabela_suja, conexao)
        anon = resultado["etapas"][-1]  # última etapa é resumo
        # Verificar que a tabela anon foi criada com CPF mascarado
        tabelas = [r[0] for r in conexao.execute("SHOW TABLES").fetchall()]
        anon_tabela = [t for t in tabelas if "_anon" in t]
        assert len(anon_tabela) > 0
        # Verificar que CPF foi mascarado na tabela anon
        cpf = conexao.execute(f"SELECT cpf FROM {anon_tabela[0]} LIMIT 1").fetchone()[0]
        assert "12345678901" not in cpf


# ── Etapa: Resumo ──────────────────────────────────────────────────


class TestEtapaResumo:
    def test_resumo_executado(self, pipeline, conexao, tabela_suja):
        resultado = pipeline.executar(tabela_suja, conexao)
        etapas = {e["nome"]: e for e in resultado["etapas"]}
        assert "resumo" in etapas
        assert etapas["resumo"]["sucesso"] is True

    def test_resumo_texto(self, pipeline, conexao, tabela_suja):
        resultado = pipeline.executar(tabela_suja, conexao)
        resumo = [e for e in resultado["etapas"] if e["nome"] == "resumo"][0]
        assert "texto" in resumo
        assert len(resumo["texto"]) > 0


# ── Erros ──────────────────────────────────────────────────────────


class TestErros:
    def test_tabela_inexistente_erro(self, pipeline, conexao):
        resultado = pipeline.executar("tabela_fantasma", conexao)
        assert resultado["sucesso"] is False
        assert "erro" in resultado

    def test_pular_etapas(self, pipeline, conexao, tabela_suja):
        resultado = pipeline.executar(tabela_suja, conexao, etapas=["profiling", "limpeza"])
        etapas = [e["nome"] for e in resultado["etapas"]]
        assert etapas == ["profiling", "limpeza"]
