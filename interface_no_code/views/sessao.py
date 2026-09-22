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


@login_required
def relatorio_sessao(request, session_id):
    """Relatório final da sessão (rastreio, passos, custo, decisões)."""
    sessao = get_object_or_404(AgentSession, pk=session_id)
    # Permitir acesso se é do próprio usuário OU se é sessão de sistema (agendamento)
    if sessao.employee is not None and sessao.employee != request.user.employee:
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