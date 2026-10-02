"""Recuperacao vetorial top-k por escopo (departamento) e em uniao de camadas.

Suporta threshold de similaridade configuravel por tenant para filtrar
resultados de baixa qualidade.
"""

import logging

from rag.backend_vetorial import consultar_vetores, consultar_vetores_escopos

logger = logging.getLogger(__name__)

CAMADAS_PADRAO = ("agente", "departamento", "empresa")


def _obter_config_rag(tenant_id: str):
    """Busca a config RAG do tenant (lazy, sem cache)."""
    try:
        from multi_tenant.models import Tenant
        from rag.models import TenantRagConfig

        tenant = Tenant.objects.filter(id=tenant_id).first()
        if tenant:
            return TenantRagConfig.objects.filter(tenant=tenant).first()
    except Exception:  # noqa: BLE001
        pass
    return None


def _filtrar_por_similaridade(
    itens: list[dict],
    *,
    threshold: float = 0.500,
) -> list[dict]:
    """Remove itens com score abaixo do threshold de similaridade.

    O thresholdpadrao e 0.500 (50%). Apenas chunks com score >= threshold
    sao retornados ao usuario.
    """
    if threshold <= 0:
        return itens
    filtrados = [item for item in itens if item.get("score", 0) >= threshold]
    removidos = len(itens) - len(filtrados)
    if removidos > 0:
        logger.debug(
            "Filtrados %d chunks com score < %.2f",
            removidos,
            threshold,
        )
    return filtrados


def recuperar_chunks(
    *,
    tenant_id: str,
    department_id: str,
    consulta: str,
    top_k: int = 20,
    threshold: float | None = None,
) -> list[dict]:
    """Recupera os chunks mais relevantes dentro do departamento.

    Args:
        tenant_id: UUID do tenant.
        department_id: UUID do departamento.
        consulta: texto da pergunta.
        top_k: numero de resultados.
        threshold: score minimo de similaridade (None = usar config do tenant).

    Returns:
        Lista de dicts com ``chroma_id``, ``texto``, ``source`` e ``score``.
    """
    if threshold is None:
        rag_cfg = _obter_config_rag(tenant_id)
        threshold = float(rag_cfg.similaridade_minima) if rag_cfg else 0.500

    resultados = consultar_vetores(
        tenant_id=tenant_id,
        department_id=department_id,
        consulta=consulta,
        top_k=top_k,
    )
    return _filtrar_por_similaridade(resultados, threshold=threshold)


def _camadas_do_agente(agent_template, camadas: list[str]) -> list[dict]:
    """Converte camadas selecionadas do agente em filtros da base vetorial."""
    tenant_id = str(agent_template.department.tenant_id)
    department_id = str(agent_template.department_id)
    agent_template_id = str(agent_template.id)
    resultado = []
    for camada in camadas:
        if camada == "empresa":
            resultado.append({"tipo": "empresa"})
        elif camada == "departamento":
            resultado.append({"tipo": "departamento", "department_id": department_id})
        elif camada == "agente":
            resultado.append(
                {
                    "tipo": "agente",
                    "department_id": department_id,
                    "agent_template_id": agent_template_id,
                }
            )
    return resultado


def recuperar_chunks_agente(
    agent_template,
    consulta: str,
    *,
    top_k: int = 20,
    camadas: list[str] | None = None,
    threshold: float | None = None,
) -> list[dict]:
    """Recupera chunks em uniao de camadas (agente ∪ departamento ∪ empresa).

    O isolamento e garantido por tenant: todas as camadas levam o
    ``tenant_id`` do agente.

    Args:
        agent_template: instancia de `agente_runtime.AgentTemplate`.
        consulta: texto da pergunta.
        top_k: numero de resultados da uniao.
        camadas: camadas a consultar (padrao: camadas configuradas no
            agente via ``rag_camadas``; senao as tres camadas).
        threshold: score minimo de similaridade (None = usar config do tenant).

    Returns:
        Lista de dicts com ``chroma_id``, ``texto``, ``source``, ``escopo``
        e ``score``.
    """
    if not consulta.strip():
        return []

    tenant_id = str(agent_template.department.tenant_id)

    if threshold is None:
        rag_cfg = _obter_config_rag(tenant_id)
        threshold = float(rag_cfg.similaridade_minima) if rag_cfg else 0.500

    if camadas is None:
        camadas = list(agent_template.rag_camadas or CAMADAS_PADRAO)

    filtros = _camadas_do_agente(agent_template, camadas)
    if not filtros:
        return []

    resultados = consultar_vetores_escopos(
        tenant_id=tenant_id,
        consulta=consulta,
        top_k=top_k,
        camadas=filtros,
    )
    return _filtrar_por_similaridade(resultados, threshold=threshold)
