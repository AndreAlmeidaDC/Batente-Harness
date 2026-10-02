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


def verificar_conexao_parametros(uri: str, username: str, password: str) -> str | None:
    """Testa a conectividade com URI/credenciais informados pelo usuario (item 8).

    Diferente de :func:`verificar_conexao` (driver global de env), usa os
    parametros que o supervisor acabou de digitar na tela de configuracao
    RAG — ligar o Neo4j sem servidor rodando e recusado ali mesmo.

    Args:
        uri: URI Bolt informada (ex.: ``neo4j://localhost:7687``).
        username: usuario informado.
        password: senha informada.

    Returns:
        ``None`` quando conecta; senao o motivo (pt-BR) para a mensagem.
    """
    driver = None
    try:
        driver = GraphDatabase.driver(uri, auth=(username, password))
        driver.verify_connectivity()
        return None
    except Exception as exc:  # noqa: BLE001
        logger.warning("Neo4j (%s) indisponivel: %s", uri, exc)
        return str(exc) or type(exc).__name__
    finally:
        if driver is not None:
            driver.close()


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
