"""Conexão com o Neo4j (driver Bolt) e executor de Cypher."""

import logging

from neo4j import GraphDatabase

from rag import config

logger = logging.getLogger(__name__)

_driver = None


def obter_driver():
    """Retorna o driver Neo4j (lazy singleton)."""
    global _driver
    if _driver is None:
        if not config.NEO4J_PASSWORD:
            raise ConnectionError("NEO4J_PASSWORD não configurado.")
        _driver = GraphDatabase.driver(
            config.NEO4J_URI,
            auth=(config.NEO4J_USERNAME, config.NEO4J_PASSWORD),
        )
    return _driver


def verificar_conexao() -> bool:
    """Verifica a conectividade com o Neo4j."""
    try:
        driver = obter_driver()
        driver.verify_connectivity()
        return True
    except Exception as exc:  # noqa: BLE001
        logger.warning("Neo4j indisponível: %s", exc)
        return False


def executar_cypher(cypher: str, parametros: dict | None = None) -> list[dict]:
    """Executa um comando Cypher e retorna os registros."""
    driver = obter_driver()
    parametros = parametros or {}
    try:
        with driver.session() as sessao:
            resultado = sessao.run(cypher, **parametros)
            return [dict(r) for r in resultado]
    except Exception as exc:  # noqa: BLE001
        logger.error("Erro no Cypher: %s", exc)
        raise


def executar_em_lote(comandos: list[str], *, tamanho_lote: int = 50) -> int:
    """Executa comandos Cypher em lotes/transações.

    Args:
        comandos: lista de strings Cypher.
        tamanho_lote: comandos por transação.

    Returns:
        Número de comandos executados.
    """
    driver = obter_driver()
    executados = 0
    with driver.session() as sessao:
        for i in range(0, len(comandos), tamanho_lote):
            lote = comandos[i : i + tamanho_lote]
            with sessao.begin_transaction() as tx:
                for comando in lote:
                    tx.run(comando)
                tx.commit()
            executados += len(lote)
    return executados