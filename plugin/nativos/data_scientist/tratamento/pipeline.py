# TRACE: 008-alta-coesao-baixo-acoplamento | PipelineTratamento — orquestra as 4 etapas de tratamento de dados. | sha256:929881b7
"""PipelineTratamento — orquestra as 4 etapas de tratamento de dados.

Profiling → Limpeza → Anonimização → Resumo (preparação para LLM).
"""

from __future__ import annotations

import logging
from typing import Any

import duckdb

from plugin.nativos.data_scientist.tratamento.profiler import DataProfiler
from plugin.nativos.data_scientist.tratamento.cleaner import DataCleaner
from plugin.nativos.data_scientist.tratamento.anonymizer import DataAnonymizer
from plugin.nativos.data_scientist.tratamento.preparador import PreparadorDados

logger = logging.getLogger(__name__)

ETAPAS_PADRAO = ["profiling", "limpeza", "anonimizacao", "resumo"]


class PipelineTratamento:
    """Orquestra o pipeline completo de tratamento de dados."""

    def __init__(self) -> None:
        self.profiler = DataProfiler()
        self.cleaner = DataCleaner()
        self.anonymizer = DataAnonymizer()
        self.preparador = PreparadorDados()

    def executar(
        self,
        nome_tabela: str,
        conn: duckdb.DuckDBPyConnection,
        etapas: list[str] | None = None,
        **kwargs: Any,
    ) -> dict[str, Any]:
        """Executa o pipeline de tratamento.

        Args:
            nome_tabela: Tabela DuckDB a processar.
            conn: Conexão DuckDB.
            etapas: Lista de etapas (None = todas).
            **kwargs: Parâmetros extras (ex: strategies de nulos).

        Returns:
            Dict com resultado do pipeline.
        """
        etapas_executar = etapas or ETAPAS_PADRAO

        # Valida tabela
        if not self._tabela_existe(nome_tabela, conn):
            return {
                "sucesso": False,
                "erro": f"Tabela '{nome_tabela}' não encontrada",
                "tabela_origem": nome_tabela,
                "tabela_final": None,
                "etapas": [],
            }

        resultado_etapas: list[dict] = []
        tabela_atual = nome_tabela

        try:
            # 1. Profiling
            if "profiling" in etapas_executar:
                resultado_etapas.append(self._executar_profiling(tabela_atual, conn))

            # 2. Limpeza
            if "limpeza" in etapas_executar:
                resultado_limpeza = self._executar_limpeza(tabela_atual, conn, **kwargs)
                resultado_etapas.append(resultado_limpeza)
                tabela_limpa = resultado_limpeza.get("tabela_destino", f"{tabela_atual}_limpa")
                tabela_atual = tabela_limpa

            # 3. Anonimização
            if "anonimizacao" in etapas_executar:
                resultado_anon = self._executar_anonimizacao(tabela_atual, conn)
                resultado_etapas.append(resultado_anon)

            # 4. Resumo
            if "resumo" in etapas_executar:
                resultado_etapas.append(self._executar_resumo(tabela_atual, conn))

            return {
                "sucesso": True,
                "tabela_origem": nome_tabela,
                "tabela_final": tabela_atual,
                "etapas": resultado_etapas,
            }

        except Exception as e:
            logger.error("Erro no pipeline: %s", e)
            return {
                "sucesso": False,
                "erro": str(e),
                "tabela_origem": nome_tabela,
                "tabela_final": tabela_atual,
                "etapas": resultado_etapas,
            }

    # ── Execução de cada etapa ───────────────────────────────────────

    def _executar_profiling(self, tabela: str, conn: duckdb.DuckDBPyConnection) -> dict[str, Any]:
        """Executa profiling da tabela."""
        resultado = self.profiler.perfilar(tabela, conn)
        return {
            "nome": "profiling",
            "sucesso": True,
            "score": resultado.get("qualidade_geral", 0),
            "total_colunas": resultado.get("total_colunas", 0),
            "total_linhas": resultado.get("total_linhas", 0),
        }

    def _executar_limpeza(
        self, tabela: str, conn: duckdb.DuckDBPyConnection, **kwargs: Any
    ) -> dict[str, Any]:
        """Executa limpeza (dedup + tipos + nulos)."""
        resultado = self.cleaner.limpar(tabela, conn, **kwargs)
        return {
            "nome": "limpeza",
            "sucesso": True,
            "tabela_destino": resultado["tabela_resultado"],
            "duplicatas_removidas": 0,
            "linhas_originais": resultado["linhas_origem"],
            "linhas_finais": resultado["linhas_resultado"],
        }

    def _executar_anonimizacao(
        self, tabela: str, conn: duckdb.DuckDBPyConnection
    ) -> dict[str, Any]:
        """Executa anonimização de PII."""
        resultado = self.anonymizer.anonimizar(tabela, conn)
        return {
            "nome": "anonimizacao",
            "sucesso": True,
            "colunas_anonimizadas": resultado["colunas_anonimizadas"],
            "tabela_anon": resultado["tabela_resultado"],
        }

    def _executar_resumo(self, tabela: str, conn: duckdb.DuckDBPyConnection) -> dict[str, Any]:
        """Gera resumo natural para LLM."""
        resultado = self.preparador.resumir_tabela(tabela, conn)
        return {
            "nome": "resumo",
            "sucesso": True,
            "texto": resultado["texto_resumo"],
            "tem_nulos": resultado["tem_nulos"],
            "total_linhas": resultado["total_linhas"],
        }

    # ── Helpers ──────────────────────────────────────────────────────

    def _tabela_existe(self, tabela: str, conn: duckdb.DuckDBPyConnection) -> bool:
        """Verifica se tabela existe."""
        tabelas = [r[0] for r in conn.execute("SHOW TABLES").fetchall()]
        return tabela in tabelas
