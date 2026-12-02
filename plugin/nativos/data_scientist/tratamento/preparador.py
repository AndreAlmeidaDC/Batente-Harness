# TRACE: 008-alta-coesao-baixo-acoplamento | PreparadorDados — gera resumo natural de tabelas para o agente LLM. | sha256:08b55b1f
"""PreparadorDados — gera resumo natural de tabelas para o agente LLM.

Converte metadados de uma tabela DuckDB em texto descritivo que o LLM
pode consumir diretamente para tomar decisões sobre análise.
"""

from __future__ import annotations

import logging
from typing import Any

import duckdb

from ferramentas.sql_seguro import citar, validar_identificador

logger = logging.getLogger(__name__)


class PreparadorDados:
    """Gera resumo natural (textual + estruturado) de tabelas DuckDB."""

    def resumir_tabela(self, nome_tabela: str, conn: duckdb.DuckDBPyConnection) -> dict[str, Any]:
        """Gera resumo completo de uma tabela.

        Returns:
            Dict com colunas, texto_resumo e metadados gerais.
        """
        nome_tabela = validar_identificador(nome_tabela)
        colunas = self._analisar_colunas(nome_tabela, conn)
        total_linhas = conn.execute(f"SELECT COUNT(*) FROM {citar(nome_tabela)}").fetchone()[0]
        tem_nulos = any(c["nulos"] > 0 for c in colunas)

        texto = self._gerar_texto(nome_tabela, colunas, total_linhas, tem_nulos)

        return {
            "nome_tabela": nome_tabela,
            "total_linhas": total_linhas,
            "colunas": colunas,
            "tem_nulos": tem_nulos,
            "texto_resumo": texto,
        }

    # ── Métodos internos ─────────────────────────────────────────────

    def _analisar_colunas(
        self, tabela: str, conn: duckdb.DuckDBPyConnection
    ) -> list[dict[str, Any]]:
        """Analisa cada coluna da tabela."""
        schema = self._obter_schema(tabela, conn)
        colunas = []

        for col_info in schema:
            nome = col_info[0]
            tipo_raw = col_info[1]

            colunas.append(
                {
                    "nome": nome,
                    "tipo": self._simplificar_tipo(tipo_raw),
                    "tipo_raw": tipo_raw,
                    **self._metricas_coluna(nome, tabela, conn),
                }
            )

        return colunas

    def _obter_schema(self, tabela: str, conn: duckdb.DuckDBPyConnection) -> list[tuple]:
        """Obtém schema via information_schema."""
        return conn.execute(
            "SELECT column_name, data_type FROM information_schema.columns "
            "WHERE table_schema = 'main' AND table_name = ? "
            "ORDER BY ordinal_position",
            [tabela],
        ).fetchall()

    def _metricas_coluna(
        self, coluna: str, tabela: str, conn: duckdb.DuckDBPyConnection
    ) -> dict[str, Any]:
        """Calcula métricas básicas de uma coluna."""
        t = citar(validar_identificador(tabela))
        c = citar(validar_identificador(coluna))
        total = conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        nulos = conn.execute(f"SELECT COUNT(*) FROM {t} WHERE {c} IS NULL").fetchone()[0]
        unicos = conn.execute(f"SELECT COUNT(DISTINCT {c}) FROM {t}").fetchone()[0]

        resultado: dict[str, Any] = {
            "total": total,
            "nulos": nulos,
            "valores_unicos": unicos,
        }

        # Métricas para numéricos
        if self._eh_numerico(coluna, tabela, conn):
            stats = conn.execute(f"""
                SELECT
                    AVG({c}),
                    MEDIAN({c}),
                    STDDEV({c}),
                    MIN({c}),
                    MAX({c})
                FROM {t} WHERE {c} IS NOT NULL
            """).fetchone()
            if stats and stats[0] is not None:
                resultado["media"] = round(float(stats[0]), 2)
                resultado["mediana"] = round(float(stats[1]), 2)
                resultado["std"] = round(float(stats[2]) if stats[2] else 0, 2)
                resultado["min"] = float(stats[3])
                resultado["max"] = float(stats[4])

        # Frequência para categóricos com poucos valores
        elif unicos <= 20:
            freq = conn.execute(f"""
                SELECT {c}, COUNT(*) as cnt
                FROM {t} WHERE {c} IS NOT NULL
                GROUP BY {c} ORDER BY cnt DESC LIMIT 5
            """).fetchall()
            resultado["frequencia_top"] = [{"valor": str(r[0]), "count": r[1]} for r in freq]

        return resultado

    def _eh_numerico(self, coluna: str, tabela: str, conn: duckdb.DuckDBPyConnection) -> bool:
        """Verifica se a coluna é numérica."""
        t = citar(validar_identificador(tabela))
        c = citar(validar_identificador(coluna))
        tipo = conn.execute(f"SELECT typeof({c}) FROM {t} WHERE {c} IS NOT NULL LIMIT 1").fetchone()
        if tipo:
            return (
                tipo[0] in ("INTEGER", "BIGINT", "DOUBLE", "FLOAT", "DECIMAL", "SMALLINT")
                or "DECIMAL" in tipo[0]
            )
        return False

    def _simplificar_tipo(self, tipo: str) -> str:
        """Simplifica tipo DuckDB para nome legível."""
        mapa = {
            "INTEGER": "inteiro",
            "BIGINT": "inteiro",
            "SMALLINT": "inteiro",
            "DOUBLE": "decimal",
            "FLOAT": "decimal",
            "DECIMAL": "decimal",
            "VARCHAR": "texto",
            "DATE": "data",
            "TIMESTAMP": "data_hora",
            "BOOLEAN": "booleano",
        }
        tipo_upper = tipo.upper()
        if "DECIMAL" in tipo_upper:
            return "decimal"
        return mapa.get(tipo_upper, "texto")

    def _gerar_texto(
        self,
        nome: str,
        colunas: list[dict],
        total: int,
        tem_nulos: bool,
    ) -> str:
        """Gera texto descritivo natural."""
        linhas = [f"Tabela '{nome}' com {total} registros e {len(colunas)} colunas."]

        for col in colunas:
            desc = f"  - {col['nome']} ({col['tipo']})"
            if col["nulos"] > 0:
                desc += f", {col['nulos']} nulos"
            if col["valores_unicos"] <= 10:
                desc += f", {col['valores_unicos']} valores únicos"
            linhas.append(desc)

        if tem_nulos:
            linhas.append("⚠ Tabela contém valores nulos que podem precisar de tratamento.")

        return "\n".join(linhas)
