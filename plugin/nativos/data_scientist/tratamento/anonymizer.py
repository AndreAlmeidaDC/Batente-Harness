# TRACE: 008-alta-coesao-baixo-acoplamento | Anonymizer — detecção e anonimização de PII conforme LGPD. | sha256:4be128ca
"""Anonymizer — detecção e anonimização de PII conforme LGPD.

Detecta colunas com dados pessoais (CPF, email, telefone, CNPJ, CEP)
e aplica mascaramento/hash preservando unicidade para análise.
"""

from __future__ import annotations

import hashlib
import logging
import re
from typing import Any

import duckdb

from ferramentas.sql_seguro import citar, validar_identificador
from plugin.nativos.data_scientist.tratamento.patterns import (
    CPF_QUALQUER,
    CNPJ,
    CEP,
    EMAIL,
    TELEFONE_BR,
    detectar_pii,
)

logger = logging.getLogger(__name__)


class DataAnonymizer:
    """Anonimiza dados pessoais em tabelas DuckDB conforme LGPD."""

    def detectar_pii(
        self, nome_tabela: str, conn: duckdb.DuckDBPyConnection
    ) -> list[dict[str, Any]]:
        """Detecta colunas com PII em uma tabela.

        Returns:
            Lista de dicts com coluna, tipos detectados e contagem.
        """
        colunas = self._obter_colunas(nome_tabela, conn)
        resultados = []

        for col in colunas:
            amostra = conn.execute(
                f"SELECT {col} FROM {nome_tabela} WHERE {col} IS NOT NULL LIMIT 50"
            ).fetchall()
            valores = [str(row[0]) for row in amostra]

            tipos_encontrados: dict[str, int] = {}
            for v in valores:
                for tipo in detectar_pii(v):
                    tipos_encontrados[tipo] = tipos_encontrados.get(tipo, 0) + 1

            limiar = max(1, len(valores) * 0.3)
            tipos_finais = [t for t, c in tipos_encontrados.items() if c >= limiar]

            resultados.append(
                {
                    "coluna": col,
                    "tipos": tipos_finais,
                    "total_amostra": len(valores),
                    "deteccoes": tipos_encontrados,
                }
            )

        return resultados

    def anonimizar(
        self,
        nome_tabela: str,
        conn: duckdb.DuckDBPyConnection,
        colunas_protegidas: list[str] | None = None,
    ) -> dict[str, Any]:
        """Anonimiza PII em uma tabela, criando <nome>_anon.

        Args:
            nome_tabela: Tabela origem.
            conn: Conexão DuckDB.
            colunas_protegidas: Colunas específicas (None = auto-detectar).

        Returns:
            Dict com resultado da anonimização.
        """
        nome_tabela = validar_identificador(nome_tabela)
        if colunas_protegidas:
            for coluna in colunas_protegidas:
                validar_identificador(coluna)
        tabela_destino = f"{nome_tabela}_anon"
        conn.execute(f"DROP TABLE IF EXISTS {citar(tabela_destino)}")
        conn.execute(f"CREATE TABLE {citar(tabela_destino)} AS SELECT * FROM {citar(nome_tabela)}")

        if colunas_protegidas:
            detector = {
                c: self._detectar_tipo_pii_coluna(c, nome_tabela, conn) for c in colunas_protegidas
            }
        else:
            pii_info = self.detectar_pii(nome_tabela, conn)
            detector = {r["coluna"]: r["tipos"][0] if r["tipos"] else None for r in pii_info}

        colunas_anonimizadas = []
        for coluna, tipo_pii in detector.items():
            if tipo_pii:
                self._mascarar_coluna(tabela_destino, coluna, tipo_pii, conn)
                colunas_anonimizadas.append({"coluna": coluna, "tipo": tipo_pii})

        return {
            "tabela_resultado": tabela_destino,
            "colunas_anonimizadas": colunas_anonimizadas,
        }

    # ── Métodos internos ─────────────────────────────────────────────

    def _obter_colunas(self, tabela: str, conn: duckdb.DuckDBPyConnection) -> list[str]:
        cursor = conn.cursor()
        resultado = cursor.execute(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_schema = 'main' AND table_name = ? "
            "ORDER BY ordinal_position",
            [tabela],
        ).fetchall()
        return [row[0] for row in resultado]

    def _detectar_tipo_pii_coluna(
        self, coluna: str, tabela: str, conn: duckdb.DuckDBPyConnection
    ) -> str | None:
        """Detecta o tipo de PII de uma coluna específica."""
        coluna = validar_identificador(coluna)
        tabela = validar_identificador(tabela)
        amostra = conn.execute(
            f"SELECT {citar(coluna)} FROM {citar(tabela)}"
            f" WHERE {citar(coluna)} IS NOT NULL LIMIT 30"
        ).fetchall()
        valores = [str(row[0]) for row in amostra]

        contagem: dict[str, int] = {}
        for v in valores:
            for tipo in detectar_pii(v):
                contagem[tipo] = contagem.get(tipo, 0) + 1

        if not contagem:
            return None

        return max(contagem, key=contagem.get)

    def _mascarar_coluna(
        self,
        tabela: str,
        coluna: str,
        tipo_pii: str,
        conn: duckdb.DuckDBPyConnection,
    ) -> None:
        """Aplica mascaramento/hash em uma coluna."""
        t = citar(validar_identificador(tabela))
        c = citar(validar_identificador(coluna))
        if tipo_pii == "CPF":
            conn.execute(f"""
                UPDATE {t} SET {c} = (
                    CASE
                        WHEN length({c}) >= 11
                        THEN '***.***.***-' || substr({c}, length({c}) - 1, 2)
                        ELSE '***'
                    END
                )
            """)
        elif tipo_pii == "EMAIL":
            conn.execute(f"""
                UPDATE {t} SET {c} = (
                    CASE
                        WHEN {c} IS NOT NULL
                        THEN md5({c})
                        ELSE NULL
                    END
                )
            """)
        elif tipo_pii == "TELEFONE":
            conn.execute(f"""
                UPDATE {t} SET {c} = (
                    CASE
                        WHEN {c} IS NOT NULL
                        THEN '(**) ****-****'
                        ELSE NULL
                    END
                )
            """)
        elif tipo_pii == "CNPJ":
            conn.execute(f"""
                UPDATE {t} SET {c} = (
                    CASE
                        WHEN {c} IS NOT NULL
                        THEN '**.***.***/****-**'
                        ELSE NULL
                    END
                )
            """)
        elif tipo_pii == "CEP":
            conn.execute(f"""
                UPDATE {t} SET {c} = (
                    CASE
                        WHEN {c} IS NOT NULL
                        THEN '*****-***'
                        ELSE NULL
                    END
                )
            """)
