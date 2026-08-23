"""Geração de Cypher determinístico idempotente (MERGE).

Nós carregam ``tenant_id``/``department_id`` para isolar o grafo por
departamento. O ``id`` estável por entidade permite MERGE idempotente:
re-indexação não duplica.
"""

import hashlib
import logging

logger = logging.getLogger(__name__)


def id_entidade(*, tenant_id: str, department_id: str, nome: str) -> str:
    """Gera um ID estável para a entidade no escopo do departamento."""
    base = f"{tenant_id}|{department_id}|{nome.strip().lower()}"
    return hashlib.sha1(base.encode("utf-8")).hexdigest()


def _escape_texto(valor: str) -> str:
    """Escape de string para Cypher (evita injeção via conteúdo)."""
    return str(valor).replace("\\", "\\\\").replace('"', '\\"')


def cypher_merge_entidade(entidade: dict, *, tenant_id: str, department_id: str) -> str:
    """Gera o Cypher de MERGE de um nó de entidade."""
    nome = entidade.get("nome", "")
    ent_id = id_entidade(
        tenant_id=tenant_id, department_id=department_id, nome=nome
    )
    tipo = entidade.get("tipo", "DESCONHECIDO")
    descricao = entidade.get("descricao", "")
    freq = int(entidade.get("freq", 1))

    return (
        f"MERGE (e:{tipo} {{id: '{ent_id}'}}) "
        f"ON CREATE SET e.name = '{_escape_texto(nome)}', "
        f"e.description = '{_escape_texto(descricao)}', "
        f"e.freq = {freq}, e.tenantId = '{tenant_id}', "
        f"e.departmentId = '{department_id}' "
        f"ON MATCH SET e.freq = e.freq + {freq}"
    )


def cypher_merge_relacao(relacao: dict, *, tenant_id: str, department_id: str) -> str:
    """Gera o Cypher de MERGE de uma relação entre duas entidades."""
    origem = relacao.get("origem", "")
    destino = relacao.get("destino", "")
    tipo = relacao.get("tipo", "RELACIONADO_A")
    descricao = relacao.get("descricao", "")
    strength = int(relacao.get("strength", 1))

    id_origem = id_entidade(tenant_id=tenant_id, department_id=department_id, nome=origem)
    id_destino = id_entidade(tenant_id=tenant_id, department_id=department_id, nome=destino)

    return (
        f"MATCH (o {{id: '{id_origem}'}}), (d {{id: '{id_destino}'}}) "
        f"WHERE o.tenantId = '{tenant_id}' AND o.departmentId = '{department_id}' "
        f"AND d.tenantId = '{tenant_id}' AND d.departmentId = '{department_id}' "
        f"MERGE (o)-[r:{tipo} {{id: '{id_origem}_{id_destino}_{tipo}'}}]->(d) "
        f"ON CREATE SET r.description = '{_escape_texto(descricao)}', "
        f"r.count = {strength}, r.strength = {strength}, "
        f"r.tenantId = '{tenant_id}', r.departmentId = '{department_id}' "
        f"ON MATCH SET r.count = r.count + {strength}, r.strength = r.strength + {strength}"
    )


def gerar_cypher_snapshot(
    snapshot: dict,
    *,
    tenant_id: str,
    department_id: str,
) -> list[str]:
    """Gera a lista de comandos Cypher para persistir o snapshot.

    Args:
        snapshot: dict com ``entidades`` e ``relacoes``.
        tenant_id: UUID do tenant.
        department_id: UUID do departamento.

    Returns:
        Lista de strings Cypher (nós primeiro, depois relações).
    """
    comandos = [
        cypher_merge_entidade(e, tenant_id=tenant_id, department_id=department_id)
        for e in snapshot.get("entidades", [])
    ]
    comandos += [
        cypher_merge_relacao(r, tenant_id=tenant_id, department_id=department_id)
        for r in snapshot.get("relacoes", [])
    ]
    return comandos