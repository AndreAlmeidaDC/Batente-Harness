# TRACE: 008-alta-coesao-baixo-acoplamento | Views sessao: relatório de sessão | sha256:a7b8c9d0
"""Views de relatório de sessão.

Este módulo contém a view de relatório final da sessão com rastreio, passos, custo e decisões.
Responsabilidade: Relatório detalhado de sessão com passos, trace, custos.
"""

from __future__ import annotations

from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, render

from agente_runtime.models import AgentSession
from interface_no_code.permissoes_ui import departments_no_escopo, employee_atual


@login_required
def relatorio_sessao(request, session_id):
    """Relatório final da sessão (rastreio, passos, custo, decisões).

    Sessão de funcionário: só o dono (mesmo tenant).
    Sessão de sistema (agendamento): department do agente no escopo
    do usuário (matriz/filial/departamento via T115).
    """
    tenant = getattr(request, "tenant", None)
    employee = employee_atual(request)
    if tenant is None or employee is None:
        return HttpResponseForbidden("Acesso negado.")
    sessao = get_object_or_404(
        AgentSession.objects.select_related(
            "employee__department__tenant",
            "agent_template__department__tenant",
        ),
        pk=session_id,
    )
    if sessao.employee_id is not None:
        permitido = (
            sessao.employee_id == employee.id and sessao.employee.department.tenant_id == tenant.id
        )
    else:
        depto_sessao = sessao.agent_template.department
        permitido = (
            depto_sessao is not None
            and depto_sessao.tenant_id == tenant.id
            and depto_sessao in departments_no_escopo(employee)
        )
    if not permitido:
        return HttpResponseForbidden("Acesso negado.")
    return render(
        request,
        "interface_no_code/relatorio_sessao.html",
        {
            "sessao": sessao,
            "steps": sessao.steps.all(),
            "trace": sessao.trace_events.all().order_by("turn", "created_at"),
            "custos": sessao.custos_recurso.all(),
        },
    )
