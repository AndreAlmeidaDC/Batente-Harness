# TRACE: 008-alta-coesao-baixo-acoplamento | Consulta de grafo via ''multi_hop''/KG do EpochDB (T030). | sha256:d95b8bf8
"""Consulta de grafo via ``multi_hop``/KG do EpochDB (T030).

Substitui ``rag.consulta_grafo`` (Neo4j/Cypher, removido em T031): as
triplas indexadas com os chunks (``metadata.triples``, D-08) são
recuperadas pelo ``buscar_grafo`` (``multi_hop``) no namespace do
departamento. Os dicionários devolvidos preservam a forma legada que
``rag.geracao.montar_contexto`` consome.

Falha do servidor tem fallback gracioso (lista vazia), como no legado.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

logger = logging.getLogger(__name__)


def _repositorio_padrao(tenant_id: str, namespace: str) -> Any:
    """Fábrica padrão: repositório EpochDB do namespace (lazy, sem ciclo)."""
    from rag.services.fachada_vetorial_epochdb import repositorio

    return repositorio(tenant_id, namespace)


def _filtros_departamento(tenant_id: str, department_id: str) -> dict[str, Any]:
    """Filtros lógicos da camada de departamento (isolamento por tenant)."""
    return {
        "tenant_id": str(tenant_id),
        "escopo": "departamento",
        "department_id": str(department_id),
    }


def _consultar_grafo(
    *,
    tenant_id: str,
    department_id: str,
    consulta: str,
    limite: int,
    saltos: int = 2,
    fabrica: Callable[[str, str], Any],
) -> list[Any]:
    """Executa o ``multi_hop`` no namespace do departamento com fallback []."""
    try:
        repositorio = fabrica(str(tenant_id), f"departamento:{department_id}")
        return list(
            repositorio.buscar_grafo(
                consulta,
                saltos=max(1, min(saltos, 10)),  # EpochDB 1.14.x: profundidade 1–10
                limite=limite,
                filtros=_filtros_departamento(tenant_id, department_id),
            )
            or []
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("Consulta ao grafo EpochDB falhou: %s", exc)
        return []


def _triplas(memorias: list[Any]) -> list[tuple[str, str, str, Any]]:
    """Achata (sujeito, predicado, objeto, memória) das memórias."""
    triplas: list[tuple[str, str, str, Any]] = []
    for memoria in memorias:
        for tripla in getattr(memoria, "triples", None) or []:
            try:
                sujeito, predicado, objeto = tripla[0], tripla[1], tripla[2]
            except (IndexError, TypeError, KeyError):
                continue
            triplas.append((str(sujeito), str(predicado), str(objeto), memoria))
    return triplas


def _descricao(memoria: Any) -> str:
    return str(getattr(memoria, "text", "") or "")[:280]


def consultar_entidades(
    *,
    tenant_id: str,
    department_id: str,
    termo: str = "",
    limite: int = 10,
    saltos: int = 2,
    fabrica: Callable[[str, str], Any] = _repositorio_padrao,
) -> list[dict]:
    """Entidades do departamento que casam com o termo (forma legada).

    ``saltos`` controla a profundidade de navegação no grafo (1–10 no EpochDB
    1.14.x; default 2 para compatibilidade com o legado).
    """
    memorias = _consultar_grafo(
        tenant_id=tenant_id,
        department_id=department_id,
        consulta=termo or " ",
        limite=limite,
        saltos=saltos,
        fabrica=fabrica,
    )
    termo_normalizado = termo.strip().lower()
    entidades: dict[str, dict] = {}
    for sujeito, _predicado, objeto, memoria in _triplas(memorias):
        for nome in (sujeito, objeto):
            if termo_normalizado and termo_normalizado not in nome.lower():
                continue
            registro = entidades.setdefault(
                nome,
                {"nome": nome, "tipos": [], "descricao": _descricao(memoria), "freq": 0},
            )
            registro["freq"] += 1
    ordenadas = sorted(entidades.values(), key=lambda item: item["freq"], reverse=True)
    return ordenadas[:limite]


def consultar_relacoes(
    *,
    tenant_id: str,
    department_id: str,
    limite: int = 10,
    saltos: int = 2,
    fabrica: Callable[[str, str], Any] = _repositorio_padrao,
) -> list[dict]:
    """Relações mais fortes do departamento (forma legada)."""
    memorias = _consultar_grafo(
        tenant_id=tenant_id,
        department_id=department_id,
        consulta=" ",
        limite=limite,
        saltos=saltos,
        fabrica=fabrica,
    )
    relacoes = []
    for sujeito, predicado, objeto, memoria in _triplas(memorias):
        relacoes.append(
            {
                "origem": sujeito,
                "tipo": predicado,
                "destino": objeto,
                "strength": 1.0,
                "descricao": _descricao(memoria),
            }
        )
    return relacoes[:limite]


def consultar_vizinhos(
    *,
    tenant_id: str,
    department_id: str,
    entidade: str,
    limite: int = 10,
    saltos: int = 2,
    fabrica: Callable[[str, str], Any] = _repositorio_padrao,
) -> list[dict]:
    """Vizinhos diretos de uma entidade no departamento (forma legada)."""
    memorias = _consultar_grafo(
        tenant_id=tenant_id,
        department_id=department_id,
        consulta=entidade,
        limite=limite,
        saltos=saltos,
        fabrica=fabrica,
    )
    alvo = entidade.strip().lower()
    vizinhos = []
    for sujeito, predicado, objeto, _memoria in _triplas(memorias):
        if alvo not in (sujeito.lower(), objeto.lower()):
            continue
        vizinhos.append({"origem": sujeito, "tipo": predicado, "destino": objeto, "strength": 1.0})
    return vizinhos[:limite]


def consultar_entity_graph(
    *,
    tenant_id: str,
    namespace: str,
    entity_id: str,
    profundidade: int = 2,
    fabrica: Callable[[str, str], Any] = _repositorio_padrao,
) -> dict[str, Any]:
    """Grafo de relações ao redor de uma entidade via ``entity_graph`` nativo.

    Suporta profundidade 1–10 hops (EpochDB 1.14.x). No modo remoto
    (RemoteEpochDB) cai de volta para ``multi_hop`` como fallback.
    """
    try:
        repositorio = fabrica(str(tenant_id), str(namespace))
        if hasattr(repositorio, "_banco") and hasattr(repositorio._banco, "entity_graph"):
            grafo = repositorio._banco.entity_graph(entity_id=entity_id, depth=profundidade)
            return {
                "nos": list(grafo.nodes),
                "arestas": [
                    {"origem": e["source"], "destino": e["target"], "predicato": e["predicate"]}
                    for e in grafo.edges
                ],
            }
    except Exception as exc:  # noqa: BLE001
        logger.warning("entity_graph nativo falhou, usando multi_hop como fallback: %s", exc)

    # Fallback para modo remoto: multi_hop
    memorias = _consultar_grafo(
        tenant_id=tenant_id,
        department_id=namespace.split(":")[-1] if ":" in namespace else namespace,
        consulta=entity_id,
        limite=20,
        saltos=profundidade,
        fabrica=fabrica,
    )
    nos = set()
    arestas = []
    for memoria in memorias:
        for s, p, o in getattr(memoria, "triples", None) or []:
            nos.add(s)
            nos.add(o)
            arestas.append({"origem": s, "destino": o, "predicato": p})
    return {"nos": list(nos), "arestas": arestas}


__all__ = [
    "consultar_entidades",
    "consultar_relacoes",
    "consultar_vizinhos",
    "consultar_entity_graph",
]
