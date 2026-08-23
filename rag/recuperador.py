"""Recuperação vetorial top-k por escopo (departamento) e em união de camadas."""

import logging

from rag.base_vetorial import consultar_vetores, consultar_vetores_escopos

logger = logging.getLogger(__name__)

CAMADAS_PADRAO = ("agente", "departamento", "empresa")


def recuperar_chunks(
    *,
    tenant_id: str,
    department_id: str,
    consulta: str,
    top_k: int = 20,
) -> list[dict]:
    """Recupera os chunks mais relevantes dentro do departamento.

    Args:
        tenant_id: UUID do tenant.
        department_id: UUID do departamento.
        consulta: texto da pergunta.
        top_k: número de resultados.

    Returns:
        Lista de dicts com ``chroma_id``, ``texto``, ``source`` e ``score``.
    """
    return consultar_vetores(
        tenant_id=tenant_id,
        department_id=department_id,
        consulta=consulta,
        top_k=top_k,
    )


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
) -> list[dict]:
    """Recupera chunks em união de camadas (agente ∪ departamento ∪ empresa).

    O isolamento é garantido por tenant: todas as camadas levam o
    ``tenant_id`` do agente.

    Args:
        agent_template: instância de `agente_runtime.AgentTemplate`.
        consulta: texto da pergunta.
        top_k: número de resultados da união.
        camadas: camadas a consultar (padrão: camadas configuradas no
            agente via ``rag_camadas``; senão as três camadas).

    Returns:
        Lista de dicts com ``chroma_id``, ``texto``, ``source``, ``escopo``
        e ``score``.
    """
    if not consulta.strip():
        return []

    if camadas is None:
        camadas = list(agent_template.rag_camadas or CAMADAS_PADRAO)

    filtros = _camadas_do_agente(agent_template, camadas)
    if not filtros:
        return []

    return consultar_vetores_escopos(
        tenant_id=str(agent_template.department.tenant_id),
        consulta=consulta,
        top_k=top_k,
        camadas=filtros,
    )