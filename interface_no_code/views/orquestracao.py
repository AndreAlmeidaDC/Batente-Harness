# TRACE: 008-alta-coesao-baixo-acoplamento | Views orquestracao: painel visual | sha256:b8c9d0e1
"""Views de orquestração visual.

Este módulo contém a view do painel de orquestração visual com workflows e status.
Responsabilidade: Painel de orquestração, workflows, agents, sessões recentes.
"""

from __future__ import annotations

from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from agente_runtime.models import AgentWorkflow, WorkflowAgent, AgentSession


@login_required
def painel_orquestracao(request):
    """Painel de orquestração visual: workflows e status de execução."""
    tenant = getattr(request, "tenant", None)
    if tenant is None:
        return render(request, "interface_no_code/erro_tenant.html", status=403)

    workflows = AgentWorkflow.objects.filter(tenant=tenant).prefetch_related("agents__template")

    workflows_com_status = []
    for wf in workflows:
        agents = wf.agents.all().select_related("template")
        sessoes = AgentSession.objects.filter(
            agent_template__in=[a.template for a in agents]
        ).order_by("-created_at")[:5]
        workflows_com_status.append(
            {
                "workflow": wf,
                "agents": agents,
                "sessoes_recentes": sessoes,
            }
        )

    return render(
        request,
        "interface_no_code/designer/orquestracao.html",
        {
            "workflows_com_status": workflows_com_status,
        },
    )
