# TRACE: 008-alta-coesao-baixo-acoplamento | View de auditoria por agente do agent_designer. | sha256:a3f48969
"""View de auditoria por agente do agent_designer."""

import logging

from django.db.models import Sum
from django.shortcuts import get_object_or_404, render

from agente_runtime.models import AgentSession, AgentTraceEvent, CustoRecurso
from interface_no_code.permissoes_ui import (
    requerir_supervisor,
    scoped_templates,
)

logger = logging.getLogger(__name__)


@requerir_supervisor
def auditoria_agente(request, template_id):
    """Auditoria por agente: trace, custos, seguranca e tool calls."""
    template = get_object_or_404(scoped_templates(request), pk=template_id)

    sessoes = AgentSession.objects.filter(agent_template=template).order_by("-created_at")
    sessoes_ids = list(sessoes.values_list("id", flat=True))

    trace_base = AgentTraceEvent.objects.filter(session__agent_template=template).select_related(
        "session"
    )
    trace = trace_base.order_by("-created_at")[:200]
    custos = CustoRecurso.objects.filter(agent_template=template)
    custo_total = custos.aggregate(total=Sum("custo"))["total"] or 0
    custos_por_recurso = (
        custos.values("recurso")
        .annotate(total=Sum("custo"), quantidade=Sum("quantidade"))
        .order_by("-total")
    )

    from ferramentas.models import ToolCallLog

    tool_calls = ToolCallLog.objects.filter(session__in=sessoes_ids)
    seguranca = trace_base.filter(tipo__in=["gate", "aprovacao", "verificacao"]).order_by(
        "-created_at"
    )[:100]
    aprovacoes_pendentes = sessoes.filter(status="WAITING_FOR_APPROVAL").count()

    from observabilidade.metrics import metricas_agente, metricas_modelo

    metricas = metricas_agente(str(template.id), dias=30)
    metricas_por_modelo = metricas_modelo(str(template.department.tenant_id), dias=30)

    diagnostico = []
    if not template.persona_prompt:
        diagnostico.append("Prompt de persona nao configurado")
    if not template.blueprint:
        diagnostico.append("Blueprint nao selecionado")
    if not template.model_config:
        diagnostico.append("Modelo LLM nao configurado")
    if not template.tool_allowlist:
        diagnostico.append("Nenhuma ferramenta selecionada")
    if not template.objetivos:
        diagnostico.append("Objetivos do agente nao definidos")

    return render(
        request,
        "agent_designer/auditoria.html",
        {
            "template": template,
            "sessoes": sessoes,
            "historico_execucoes": sessoes[:20],
            "trace": trace,
            "custos_por_recurso": custos_por_recurso,
            "custo_total": custo_total,
            "tool_calls": tool_calls,
            "seguranca": seguranca,
            "aprovacoes_pendentes": aprovacoes_pendentes,
            "metricas": metricas,
            "metricas_por_modelo": metricas_por_modelo,
            "diagnostico": diagnostico,
            "prontidao": len(diagnostico) == 0,
        },
    )
