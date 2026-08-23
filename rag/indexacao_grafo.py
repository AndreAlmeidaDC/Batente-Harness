"""Persistência do snapshot de conhecimento no Neo4j."""

import logging

from rag.cypher import gerar_cypher_snapshot
from rag.neo4j import executar_em_lote, verificar_conexao

logger = logging.getLogger(__name__)


def indexar_snapshot_no_grafo(
    snapshot: dict,
    *,
    tenant_id: str,
    department_id: str,
) -> int:
    """Persiste entidades e relações no Neo4j.

    Args:
        snapshot: dict com ``entidades`` e ``relacoes``.
        tenant_id: UUID do tenant.
        department_id: UUID do departamento.

    Returns:
        Número de comandos Cypher executados. Retorna 0 se o Neo4j
        estiver indisponível (fallback gracioso).
    """
    if not verificar_conexao():
        logger.warning("Neo4j indisponível; grafo não atualizado.")
        return 0

    comandos = gerar_cypher_snapshot(
        snapshot, tenant_id=tenant_id, department_id=department_id
    )
    if not comandos:
        return 0
    return executar_em_lote(comandos)