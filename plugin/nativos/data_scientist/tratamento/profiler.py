# TRACE: 008-alta-coesao-baixo-acoplamento | Profiler de dados — gera relatório de qualidade de tabelas DuckDB. | sha256:48da59e9
"""Profiler de dados — gera relatório de qualidade de tabelas DuckDB.

Executa SQL para detectar tipos, nulos, duplicatas, PII e calcular
um score de qualidade geral (0-100).
"""

from __future__ import annotations

import logging
from typing import Any

import duckdb

from ferramentas.sql_seguro import citar, validar_identificador
from plugin.nativos.data_scientist.tratamento.patterns import (
    COLUNAS_CATEGORICAS,
    COLUNAS_ID,
    COLUNAS_TEMPORAIS,
    COLUNAS_VALOR,
    detectar_pii,
    eh_data,
    eh_formato_br,
    eh_formato_us,
    normalizar_coluna,
)

logger = logging.getLogger(__name__)


class DataProfiler:
    """Analisa uma tabela DuckDB e gera relatório de qualidade."""

    def perfilar(
        self,
        nome_tabela: str,
        conexao: duckdb.DuckDBPyConnection | None = None,
        colunas: list[str] | None = None,
    ) -> dict[str, Any]:
        """Executa profiling completo da tabela.

        Args:
            nome_tabela: Nome da tabela no DuckDB.
            conexao: Conexão DuckDB (usa singleton se None).
            colunas: Colunas específicas para perfilar (vazio = todas).

        Returns:
            Dict com relatório completo de qualidade.

        Raises:
            ValueError: Se a tabela não existir ou o nome for inválido.
        """
        nome_tabela = validar_identificador(nome_tabela)
        if conexao is None:
            from ferramentas.duckdb_engine import conexao as obter_conexao

            conexao = obter_conexao()

        if not self._tabela_existe(nome_tabela, conexao):
            raise ValueError(f"Tabela '{nome_tabela}' não encontrada no DuckDB.")

        total_linhas = self._contar_linhas(nome_tabela, conexao)
        nomes_colunas = self._obter_colunas(nome_tabela, conexao)

        if colunas:
            nomes_colunas = [c for c in nomes_colunas if c in colunas]

        colunas_info = []
        problemas = []

        for nome_col in nomes_colunas:
            info = self._perfilar_coluna(nome_tabela, nome_col, conexao, total_linhas)
            colunas_info.append(info)

            # Coleta problemas
            if info["nulos_pct"] > 0.05:
                severity = "HIGH" if info["nulos_pct"] > 0.2 else "MEDIUM"
                problemas.append(
                    {
                        "tipo": "nulos",
                        "coluna": nome_col,
                        "severity": severity,
                        "detalhe": f"{info['nulos_pct']:.1%} de nulos ({info['nulos']}/{total_linhas})",
                    }
                )

            if info["pii_detectado"]:
                problemas.append(
                    {
                        "tipo": "pii",
                        "coluna": nome_col,
                        "severity": "CRITICAL",
                        "detalhe": f"PII detectado: {', '.join(info['pii_detectado'])}",
                    }
                )

        # Duplicatas
        duplicatas = self._contar_duplicatas(nome_tabela, conexao)
        if duplicatas > 0:
            problemas.append(
                {
                    "tipo": "duplicatas",
                    "coluna": None,
                    "severity": "HIGH",
                    "detalhe": f"{duplicatas} linhas completamente duplicadas",
                }
            )

        qualidade = self._calcular_score(colunas_info, duplicatas, total_linhas)

        return {
            "tabela": nome_tabela,
            "total_linhas": total_linhas,
            "total_colunas": len(nomes_colunas),
            "qualidade_geral": qualidade,
            "colunas": colunas_info,
            "duplicatas": duplicatas,
            "problemas": problemas,
        }

    # ── Métodos internos ─────────────────────────────────────────────

    def _tabela_existe(self, nome: str, conn: duckdb.DuckDBPyConnection) -> bool:
        cursor = conn.cursor()
        resultado = cursor.execute(
            "SELECT COUNT(*) FROM information_schema.tables "
            "WHERE table_schema = 'main' AND table_name = ?",
            [nome],
        ).fetchone()
        return resultado[0] > 0

    def _contar_linhas(self, nome: str, conn: duckdb.DuckDBPyConnection) -> int:
        cursor = conn.cursor()
        nome = validar_identificador(nome)
        resultado = cursor.execute(f"SELECT COUNT(*) FROM {citar(nome)}").fetchone()
        return resultado[0]

    def _obter_colunas(self, nome: str, conn: duckdb.DuckDBPyConnection) -> list[str]:
        cursor = conn.cursor()
        resultado = cursor.execute(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_schema = 'main' AND table_name = ? "
            "ORDER BY ordinal_position",
            [nome],
        ).fetchall()
        return [row[0] for row in resultado]

    def _perfilar_coluna(
        self,
        tabela: str,
        coluna: str,
        conn: duckdb.DuckDBPyConnection,
        total: int,
    ) -> dict[str, Any]:
        """Analisa uma coluna individual."""
        cursor = conn.cursor()
        t = citar(validar_identificador(tabela))
        c = citar(validar_identificador(coluna))

        # Nulos
        nulos = cursor.execute(f"SELECT COUNT(*) FROM {t} WHERE {c} IS NULL").fetchone()[0]

        # Valores únicos
        unicos = cursor.execute(f"SELECT COUNT(DISTINCT {c}) FROM {t}").fetchone()[0]

        # Amostra de valores para detecção de tipo e PII
        amostra = cursor.execute(f"SELECT {c} FROM {t} WHERE {c} IS NOT NULL LIMIT 50").fetchall()
        valores = [row[0] for row in amostra]

        # Detecção de tipo
        tipo_detectado = self._detectar_tipo(coluna, valores)

        # Detecção de PII
        pii_detectado = self._detectar_pii_coluna(valores)

        # Tipo DuckDB
        tipo_duckdb = self._obter_tipo_duckdb(tabela, coluna, conn)

        return {
            "nome": coluna,
            "tipo_duckdb": tipo_duckdb,
            "tipo_detectado": tipo_detectado,
            "nulos": nulos,
            "nulos_pct": nulos / total if total > 0 else 0,
            "valores_unicos": unicos,
            "pii_detectado": pii_detectado,
            "sugestao": self._gerar_sugestao(tipo_detectado, tipo_duckdb, pii_detectado),
        }

    def _detectar_tipo(self, nome_col: str, valores: list) -> str:
        """Detecta o tipo semântico da coluna."""
        if not valores:
            return "UNKNOWN"

        nome_lower = normalizar_coluna(nome_col)

        # Checa por nome de coluna conhecido
        if nome_lower in COLUNAS_TEMPORAIS:
            return "TEMPORAL"
        if nome_lower in COLUNAS_CATEGORICAS:
            return "CATEGORICAL"
        if nome_lower in COLUNAS_ID:
            return "ID"
        if nome_lower in COLUNAS_VALOR:
            return "NUMERIC"

        # Detecção por conteúdo
        sample = [str(v) for v in valores[:20]]

        # Temporal
        datas = sum(1 for v in sample if eh_data(v))
        if datas / len(sample) > 0.6:
            return "DATE"

        # Numérico BR
        br = sum(1 for v in sample if eh_formato_br(v))
        if br / len(sample) > 0.6:
            return "NUMERIC_BR"

        # Numérico US
        us = sum(1 for v in sample if eh_formato_us(v))
        if us / len(sample) > 0.6:
            return "NUMERIC_US"

        # Numérico genérico
        try:
            for v in sample:
                float(str(v).replace(",", "."))
            return "NUMERIC"
        except (ValueError, TypeError):
            pass

        # Categórico (poucos valores únicos)
        if len(set(sample)) <= 10 and len(sample) >= 5:
            return "CATEGORICAL"

        return "TEXT"

    def _detectar_pii_coluna(self, valores: list) -> list[str]:
        """Detecta PII em uma coluna usando amostragem."""
        tipos_encontrados: dict[str, int] = {}

        for v in valores[:30]:
            for tipo in detectar_pii(str(v)):
                tipos_encontrados[tipo] = tipos_encontrados.get(tipo, 0) + 1

        # Retorna tipos que aparecem em pelo menos 30% da amostra
        limiar = max(1, len(valores[:30]) * 0.3)
        return [tipo for tipo, count in tipos_encontrados.items() if count >= limiar]

    def _obter_tipo_duckdb(self, tabela: str, coluna: str, conn: duckdb.DuckDBPyConnection) -> str:
        """Retorna o tipo da coluna no DuckDB."""
        cursor = conn.cursor()
        resultado = cursor.execute(
            "SELECT data_type FROM information_schema.columns "
            "WHERE table_schema = 'main' AND table_name = ? AND column_name = ?",
            [tabela, coluna],
        ).fetchone()
        return resultado[0] if resultado else "UNKNOWN"

    def _gerar_sugestao(self, tipo: str, duckdb_tipo: str, pii: list[str]) -> str:
        """Gera sugestão de tratamento para a coluna."""
        sugestoes = []

        if pii:
            sugestoes.append(f"ANONIMIZAR antes de análise (LGPD): {', '.join(pii)}")

        if tipo == "NUMERIC_BR" and duckdb_tipo == "VARCHAR":
            sugestoes.append(
                "Converter para DOUBLE: CAST(REPLACE(REPLACE(col, 'R$ ', ''), '.', '') AS DOUBLE)"
            )

        if tipo == "DATE" and duckdb_tipo == "VARCHAR":
            sugestoes.append("Converter para DATE: CAST(col AS DATE)")

        if tipo == "TEMPORAL" and duckdb_tipo == "VARCHAR":
            sugestoes.append("Parsear data e converter para DATE")

        return " | ".join(sugestoes) if sugestoes else "Sem tratamento necessário"

    def _contar_duplicatas(self, tabela: str, conn: duckdb.DuckDBPyConnection) -> int:
        """Conta linhas completamente duplicadas."""
        cursor = conn.cursor()
        t = citar(validar_identificador(tabela))
        total = cursor.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        distinctos = cursor.execute(
            f"SELECT COUNT(*) FROM (SELECT DISTINCT * FROM {t})"
        ).fetchone()[0]
        return max(0, total - distinctos)

    def _calcular_score(
        self,
        colunas: list[dict],
        duplicatas: int,
        total: int,
    ) -> int:
        """Calcula score de qualidade geral (0-100).

        Fatores:
        - Completude (nulos): 40% do peso
        - Duplicatas: 25% do peso
        - Consistência de tipo: 20% do peso
        - PII presente: 15% do peso (penaliza)
        """
        if total == 0:
            return 0

        # Completude: 100% = 100, 0% = 0
        nulos_total = sum(c["nulos"] for c in colunas)
        total_celulas = total * len(colunas) if colunas else 1
        completude = max(0, 100 - (nulos_total / total_celulas * 100))

        # Duplicatas: sem duplicatas = 100
        duplicidade = max(0, 100 - (duplicatas / total * 100))

        # Consistência: colunas com tipo detectado vs total
        com_tipo = sum(1 for c in colunas if c["tipo_detectado"] != "UNKNOWN")
        consistencia = (com_tipo / len(colunas) * 100) if colunas else 100

        # PII: sem PII = 100, com PII = 50
        tem_pii = any(c["pii_detectado"] for c in colunas)
        pii_score = 50 if tem_pii else 100

        # Média ponderada
        score = completude * 0.40 + duplicidade * 0.25 + consistencia * 0.20 + pii_score * 0.15

        return min(100, max(0, round(score)))
