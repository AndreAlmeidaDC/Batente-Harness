"""Consultas ao grafo Neo4j com escopo por departamento.

Recupera entidades e relações do departamento que tenham relação
semântica com os termos da consulta (busca por similaridade de nome).
Fallback gracioso quando o Neo4j está indisponível.
"""

import logging

from rag.neo4j import executar_cypher, verificar_conexao

logger = logging.getLogger(__name__)

CYPHER_ENTIDADES = (
    "MATCH (e) "
    "WHERE e.tenantId = $tenant_id AND e.departmentId = $department_id "
    "AND (toLower(e.name) CONTAINS toLower($termo) OR $termo = '') "
    "RETURN e.name AS nome, labels(e) AS tipos, e.description AS descricao, e.freq AS freq "
    "ORDER BY e.freq DESC LIMIT $limite"
)

CYPHER_RELACOES = (
    "MATCH (o)-[r]->(d) "
    "WHERE o.tenantId = $tenant_id AND o.departmentId = $department_id "
    "AND r.tenantId = $tenant_id AND r.departmentId = $department_id "
    "RETURN o.name AS origem, type(r) AS tipo, d.name AS destino, r.strength AS strength, "
    "r.description AS descricao "
    "ORDER BY r.strength DESC LIMIT $limite"
)


def consultar_entidades(
    *,
    tenant_id: str,
    department_id: str,
    termo: str = "",
    limite: int = 10,
) -> list[dict]:
    """Retorna entidades do departamento que casam com o termo."""
    if not verificar_conexao():
        return []
    try:
        return executar_cypher(
            CYPHER_ENTIDADES,
            {
                "tenant_id": tenant_id,
                "department_id": department_id,
                "termo": termo,
                "limite": limite,
            },
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("Consulta de entidades falhou: %s", exc)
        return []


def consultar_relacoes(
    *,
    tenant_id: str,
    department_id: str,
    limite: int = 10,
) -> list[dict]:
    """Retorna as relações mais fortes do departamento."""
    if not verificar_conexao():
        return []
    try:
        return executar_cypher(
            CYPHER_RELACOES,
            {
                "tenant_id": tenant_id,
                "department_id": department_id,
                "limite": limite,
            },
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("Consulta de relações falhou: %s", exc)
        return []


def consultar_vizinhos(
    *,
    tenant_id: str,
    department_id: str,
    entidade: str,
    limite: int = 10,
) -> list[dict]:
    """Retorna os vizinhos diretos de uma entidade no departamento."""
    if not verificar_conexao():
        return []
    cypher = (
        "MATCH (e {tenantId: $tenant_id, departmentId: $department_id})-[r]-(v) "
        "WHERE toLower(e.name) = toLower($entidade) "
        "RETURN e.name AS origem, type(r) AS tipo, v.name AS destino, r.strength AS strength "
        "ORDER BY r.strength DESC LIMIT $limite"
    )
    try:
        return executar_cypher(
            cypher,
            {
                "tenant_id": tenant_id,
                "department_id": department_id,
                "entidade": entidade,
                "limite": limite,
            },
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("Consulta de vizinhos falhou: %s", exc)
        return []
