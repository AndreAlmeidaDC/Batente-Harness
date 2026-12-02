# TRACE: 008-alta-coesao-baixo-acoplamento | Ativacao do analista de dados no ciclo de vida (provisionamento com custo). | sha256:55a46ea2
"""Ativacao do analista de dados no ciclo de vida (provisionamento com custo).

Feature 003 - Motor de Agentes (Fase 2, T025).
"""

from __future__ import annotations

from typing import Any


def ativar_analista(tenant_id: str, agent_template_id: str, custo_recurso: Any) -> dict[str, Any]:
    """Ativa o analista de dados para um tenant/agente.

    Registra o provisionamento com custo associado.
    """
    custo = custo_recurso.registrar_custo(
        tenant_id=tenant_id,
        agent_template_id=agent_template_id,
        tipo="ativacao_skill",
        descricao="ativacao da skill analista-dados",
        valor=0.0,
    )
    return {
        "skill": "analista-dados",
        "tenant_id": tenant_id,
        "agent_template_id": agent_template_id,
        "ativo": True,
        "custo_id": custo.id if hasattr(custo, "id") else None,
    }


__all__ = ["ativar_analista"]
