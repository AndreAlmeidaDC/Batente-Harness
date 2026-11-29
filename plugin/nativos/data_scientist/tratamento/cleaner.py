# TRACE: 008-alta-coesao-baixo-acoplamento | Cleaner — limpeza e normalização de dados no DuckDB. | sha256:fe28aace
"""Cleaner — limpeza e normalização de dados no DuckDB.

Remove duplicatas, converte tipos, trata nulos e cria tabela limpa.
"""

from __future__ import annotations

import logging
from typing import Any

import duckdb

from ferramentas.sql_seguro import citar, validar_identificador
from plugin.nativos.data_scientist.tratamento.patterns import (
    eh_formato_br,
    eh_formato_us,
)

logger = logging.getLogger(__name__)


class DataCleaner:
    """Limpa e normaliza dados em tabelas DuckDB."""

    def limpar(
        self,
        nome_tabela: str,
        conn: duckdb.DuckDBPyConnection,
        operacoes: list[str] | None = None,
    ) -> dict[str, Any]:
        """Executa pipeline completo de limpeza.

        Cria tabela <nome>_limpa com dados processados.
        A tabela original NÃO é modificada.

        Args:
            nome_tabela: Tabela origem.
            conn: Conexão DuckDB.
            operacoes: Lista de operações (auto, dedup, tipos, nulos).
                       None = ["auto"].

        Returns:
            Dict com resultado da limpeza.
        """
        nome_tabela = validar_identificador(nome_tabela)
        if operacoes is None:
            operacoes = ["auto"]

        tabela_destino = f"{nome_tabela}_limpa"
        destino = citar(tabela_destino)
        origem = citar(nome_tabela)
        operacoes_aplicadas = []

        # Copia tabela original
        conn.execute(f"DROP TABLE IF EXISTS {destino}")
        conn.execute(f"CREATE TABLE {destino} AS SELECT * FROM {origem}")

        total_origem = conn.execute(f"SELECT COUNT(*) FROM {origem}").fetchone()[0]

        # 1. Remover duplicatas
        if "auto" in operacoes or "dedup" in operacoes:
            dup = self._remover_duplicatas(tabela_destino, conn)
            if dup > 0:
                operacoes_aplicadas.append(
                    {
                        "operacao": "dedup",
                        "detalhe": f"{dup} duplicatas removidas",
                    }
                )

        # 2. Converter tipos (detecta automaticamente)
        if "auto" in operacoes or "tipos" in operacoes:
            colunas = self._obter_colunas(tabela_destino, conn)
            mapeamento = self._detectar_tipos(tabela_destino, colunas, conn)
            if mapeamento:
                conv = self._aplicar_conversoes(tabela_destino, conn, mapeamento)
                if conv:
                    operacoes_aplicadas.append(
                        {
                            "operacao": "tipos",
                            "detalhe": f"{len(conv)} colunas convertidas",
                            "conversoes": conv,
                        }
                    )

        # 3. Tratar nulos
        if "auto" in operacoes or "nulos" in operacoes:
            colunas = self._obter_colunas(tabela_destino, conn)
            nulos_info = self._detectar_nulos(tabela_destino, colunas, conn)
            if nulos_info:
                trat = self._aplicar_tratamento_nulos(tabela_destino, conn, nulos_info)
                if trat:
                    operacoes_aplicadas.append(
                        {
                            "operacao": "nulos",
                            "detalhe": f"{len(trat)} colunas tratadas",
                            "tratamentos": trat,
                        }
                    )

        total_resultado = conn.execute(f"SELECT COUNT(*) FROM {destino}").fetchone()[0]

        return {
            "tabela_resultado": tabela_destino,
            "linhas_origem": total_origem,
            "linhas_resultado": total_resultado,
            "operacoes": operacoes_aplicadas,
        }

    def remover_duplicatas(
        self, nome_tabela: str, conn: duckdb.DuckDBPyConnection
    ) -> dict[str, Any]:
        """Remove duplicatas de uma tabela, criando <nome>_limpa."""
        nome_tabela = validar_identificador(nome_tabela)
        tabela_destino = f"{nome_tabela}_limpa"
        destino = citar(tabela_destino)
        origem = citar(nome_tabela)
        conn.execute(f"DROP TABLE IF EXISTS {destino}")

        total_antes = conn.execute(f"SELECT COUNT(*) FROM {origem}").fetchone()[0]
        conn.execute(f"CREATE TABLE {destino} AS SELECT DISTINCT * FROM {origem}")
        total_depois = conn.execute(f"SELECT COUNT(*) FROM {destino}").fetchone()[0]
        removidas = total_antes - total_depois

        return {
            "tabela_resultado": tabela_destino,
            "duplicatas_removidas": removidas,
        }

    def converter_tipos(
        self,
        nome_tabela: str,
        conn: duckdb.DuckDBPyConnection,
        mapeamento: dict[str, str],
    ) -> dict[str, Any]:
        """Converte tipos de colunas, criando <nome>_limpa."""
        nome_tabela = validar_identificador(nome_tabela)
        tabela_destino = f"{nome_tabela}_limpa"
        destino = citar(tabela_destino)
        origem = citar(nome_tabela)
        conn.execute(f"DROP TABLE IF EXISTS {destino}")
        conn.execute(f"CREATE TABLE {destino} AS SELECT * FROM {origem}")

        conversoes = self._aplicar_conversoes(tabela_destino, conn, mapeamento)

        return {
            "tabela_resultado": tabela_destino,
            "conversoes": conversoes,
        }

    def tratar_nulos(
        self,
        nome_tabela: str,
        conn: duckdb.DuckDBPyConnection,
        estrategias: dict[str, str],
    ) -> dict[str, Any]:
        """Trata nulos conforme estratégia, criando <nome>_limpa.

        Estratégias:
        - 'mediana': preenche com mediana (numérico)
        - 'media': preenche com média (numérico)
        - 'constante': preenche com 'NÃO_INFORMADO' (texto)
        - 'remover': remove linhas com nulo
        """
        nome_tabela = validar_identificador(nome_tabela)
        tabela_destino = f"{nome_tabela}_limpa"
        destino = citar(tabela_destino)
        origem = citar(nome_tabela)
        conn.execute(f"DROP TABLE IF EXISTS {destino}")
        conn.execute(f"CREATE TABLE {destino} AS SELECT * FROM {origem}")

        tratamentos = []
        for coluna, estrategia in estrategias.items():
            c = citar(validar_identificador(coluna))
            if estrategia == "remover":
                conn.execute(f"DELETE FROM {destino} WHERE {c} IS NULL")
                tratamentos.append({"coluna": coluna, "estrategia": "remover"})
            elif estrategia == "mediana":
                conn.execute(f"""
                    UPDATE {destino} SET {c} = (
                        SELECT MEDIAN({c}) FROM {destino} WHERE {c} IS NOT NULL
                    ) WHERE {c} IS NULL
                """)
                tratamentos.append({"coluna": coluna, "estrategia": "mediana"})
            elif estrategia == "media":
                conn.execute(f"""
                    UPDATE {destino} SET {c} = (
                        SELECT AVG({c}) FROM {destino} WHERE {c} IS NOT NULL
                    ) WHERE {c} IS NULL
                """)
                tratamentos.append({"coluna": coluna, "estrategia": "media"})
            elif estrategia == "constante":
                conn.execute(f"UPDATE {destino} SET {c} = 'NAO_INFORMADO' WHERE {c} IS NULL")
                tratamentos.append({"coluna": coluna, "estrategia": "constante"})

        return {
            "tabela_resultado": tabela_destino,
            "tratamentos": tratamentos,
        }

    # ── Métodos internos ─────────────────────────────────────────────

    def _remover_duplicatas(self, tabela: str, conn: duckdb.DuckDBPyConnection) -> int:
        """Remove duplicatas in-place (sobrescreve a tabela)."""
        tabela = validar_identificador(tabela)
        t = citar(tabela)
        total_antes = conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        temp = f"_dedup_{tabela}"
        tmp = citar(temp)
        conn.execute(f"DROP TABLE IF EXISTS {tmp}")
        conn.execute(f"CREATE TABLE {tmp} AS SELECT DISTINCT * FROM {t}")
        conn.execute(f"DROP TABLE {t}")
        conn.execute(f"ALTER TABLE {tmp} RENAME TO {t}")
        total_depois = conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        return total_antes - total_depois

    def _obter_colunas(self, tabela: str, conn: duckdb.DuckDBPyConnection) -> list[str]:
        cursor = conn.cursor()
        resultado = cursor.execute(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_schema = 'main' AND table_name = ? "
            "ORDER BY ordinal_position",
            [tabela],
        ).fetchall()
        return [row[0] for row in resultado]

    def _detectar_tipos(
        self, tabela: str, colunas: list[str], conn: duckdb.DuckDBPyConnection
    ) -> dict[str, str]:
        """Detecta o tipo semântico de cada coluna para conversão."""
        mapeamento = {}
        cursor = conn.cursor()
        t = citar(validar_identificador(tabela))

        for col in colunas:
            # Pega amostra
            c = citar(validar_identificador(col))
            amostra = cursor.execute(
                f"SELECT {c} FROM {t} WHERE {c} IS NOT NULL LIMIT 20"
            ).fetchall()
            valores = [str(row[0]) for row in amostra if row[0] is not None]

            if not valores:
                continue

            # Verifica se é número BR
            br_count = sum(1 for v in valores if eh_formato_br(v))
            if br_count / len(valores) > 0.6:
                mapeamento[col] = "NUMERIC_BR"
                continue

            # Verifica se é número US
            us_count = sum(1 for v in valores if eh_formato_us(v))
            if us_count / len(valores) > 0.6:
                mapeamento[col] = "NUMERIC_US"
                continue

            # Verifica se é data
            from plugin.nativos.data_scientist.tratamento.patterns import eh_data

            data_count = sum(1 for v in valores if eh_data(v))
            if data_count / len(valores) > 0.6:
                mapeamento[col] = "DATE"

        return mapeamento

    def _aplicar_conversoes(
        self, tabela: str, conn: duckdb.DuckDBPyConnection, mapeamento: dict[str, str]
    ) -> list[dict]:
        """Aplica conversões de tipo SQL."""
        conversoes = []
        t = citar(validar_identificador(tabela))

        for coluna, tipo in mapeamento.items():
            c = citar(validar_identificador(coluna))
            if tipo == "NUMERIC_BR":
                conn.execute(f"""
                    ALTER TABLE {t} ALTER COLUMN {c} TYPE DOUBLE USING
                    CAST(
                        REPLACE(REPLACE(REPLACE(
                            CAST({c} AS VARCHAR), 'R$ ', ''
                        ), '.', ''), ',', '.')
                    AS DOUBLE)
                """)
                conversoes.append({"coluna": coluna, "de": "VARCHAR(BR)", "para": "DOUBLE"})

            elif tipo == "NUMERIC_US":
                conn.execute(f"""
                    ALTER TABLE {t} ALTER COLUMN {c} TYPE DOUBLE USING
                    CAST(REPLACE(CAST({c} AS VARCHAR), ',', '') AS DOUBLE)
                """)
                conversoes.append({"coluna": coluna, "de": "VARCHAR(US)", "para": "DOUBLE"})

            elif tipo == "DATE":
                conn.execute(f"""
                    ALTER TABLE {t} ALTER COLUMN {c} TYPE DATE USING
                    CAST(CAST({c} AS VARCHAR) AS DATE)
                """)
                conversoes.append({"coluna": coluna, "de": "VARCHAR", "para": "DATE"})

        return conversoes

    def _detectar_nulos(
        self, tabela: str, colunas: list[str], conn: duckdb.DuckDBPyConnection
    ) -> dict[str, dict]:
        """Detecta nulos e sugere tratamento."""
        nulos_info = {}
        cursor = conn.cursor()
        t = citar(validar_identificador(tabela))

        # O total da tabela não muda dentro do laço: uma única varredura
        # serve todas as colunas (antes era um COUNT(*) completo por coluna).
        total = cursor.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]

        for col in colunas:
            c = citar(validar_identificador(col))
            nulos = cursor.execute(f"SELECT COUNT(*) FROM {t} WHERE {c} IS NULL").fetchone()[0]

            if nulos == 0:
                continue

            # Detecta se é numérico
            tipo = cursor.execute(
                f"SELECT typeof({c}) FROM {t} WHERE {c} IS NOT NULL LIMIT 1"
            ).fetchone()
            tipo_str = tipo[0] if tipo else "VARCHAR"

            is_numeric = tipo_str in ("DOUBLE", "FLOAT", "INTEGER", "BIGINT", "SMALLINT")

            nulos_info[col] = {
                "nulos": nulos,
                "total": total,
                "pct": nulos / total if total > 0 else 0,
                "is_numeric": is_numeric,
                "estrategia": "mediana" if is_numeric else "constante",
            }

        return nulos_info

    def _aplicar_tratamento_nulos(
        self, tabela: str, conn: duckdb.DuckDBPyConnection, nulos_info: dict
    ) -> list[dict]:
        """Aplica tratamento de nulos."""
        tratamentos = []

        t = citar(validar_identificador(tabela))
        for coluna, info in nulos_info.items():
            estrategia = info["estrategia"]
            c = citar(validar_identificador(coluna))

            # Detecta tipo atual da coluna
            tipo_atual = conn.execute(
                f"SELECT typeof({c}) FROM {t} WHERE {c} IS NOT NULL LIMIT 1"
            ).fetchone()
            tipo_str = tipo_atual[0] if tipo_atual else "VARCHAR"

            if estrategia == "mediana" and info["is_numeric"]:
                conn.execute(f"""
                    UPDATE {t} SET {c} = (
                        SELECT MEDIAN({c}) FROM {t} WHERE {c} IS NOT NULL
                    ) WHERE {c} IS NULL
                """)
            elif "DATE" in tipo_str.upper():
                # Para colunas de data, remove linhas com nulo
                conn.execute(f"DELETE FROM {t} WHERE {c} IS NULL")
                estrategia = "remover_data"
            elif estrategia == "constante":
                conn.execute(f"UPDATE {t} SET {c} = 'NAO_INFORMADO' WHERE {c} IS NULL")

            tratamentos.append(
                {
                    "coluna": coluna,
                    "estrategia": estrategia,
                    "nulos_tratados": info["nulos"],
                }
            )

        return tratamentos
