# TRACE: 008-alta-coesao-baixo-acoplamento | Endpoint de teste sincrono para agente no designer. | sha256:508da513
"""Endpoint de teste sincrono para agente no designer."""

import logging

from django.core.serializers.json import DjangoJSONEncoder
from django.http import JsonResponse
from django.shortcuts import get_object_or_404

from agente_runtime.models import AgentSession, AgentTemplate
from interface_no_code.permissoes_ui import requerir_supervisor, tenant_do

logger = logging.getLogger(__name__)


@requerir_supervisor
def chat_teste(request, template_id):
    """Testa um agente sincronamente e retorna a resposta."""
    if request.method != "POST":
        return JsonResponse({"error": "POST required"}, status=405)

    tenant = tenant_do(request)
    template = get_object_or_404(AgentTemplate, pk=template_id, department__tenant=tenant)
    mensagem = request.POST.get("mensagem", "").strip()
    if not mensagem:
        return JsonResponse({"error": "mensagem obrigatoria"}, status=400)

    try:
        sessao = AgentSession.objects.create(
            agent_template=template,
            employee=request.user.employee,
            max_turns=5,
        )

        from agente_runtime.tasks import executar_sessao

        executar_sessao(str(sessao.id), mensagem)

        sessao.refresh_from_db()
        historico = (sessao.state_data or {}).get("messages", [])
        ultima_resposta = historico[-1].get("content", "") if historico else "Sem resposta"

        return JsonResponse(
            {
                "status": "ok",
                "session_id": str(sessao.id),
                "resposta": ultima_resposta,
                "historico": historico,
                "life_status": template.life_status,
            }
        )
    except Exception as e:
        logger.exception("Erro no chat teste")
        return JsonResponse({"error": str(e)}, status=500)


@requerir_supervisor
def chat_teste_logs(request, template_id):
    """Testa um agente e retorna logs detalhados da execucao."""
    if request.method != "POST":
        return JsonResponse({"error": "POST required"}, status=405)

    tenant = tenant_do(request)
    template = get_object_or_404(AgentTemplate, pk=template_id, department__tenant=tenant)
    mensagem = request.POST.get("mensagem", "").strip()
    if not mensagem:
        return JsonResponse({"error": "mensagem obrigatoria"}, status=400)

    try:
        sessao = AgentSession.objects.create(
            agent_template=template,
            employee=request.user.employee,
            max_turns=5,
        )

        from agente_runtime.tasks import executar_sessao

        executar_sessao(str(sessao.id), mensagem)

        sessao.refresh_from_db()
        historico = (sessao.state_data or {}).get("messages", [])
        # T167: campos reais de SessionStep/AgentTraceEvent (tool_name/
        # tool_input/tool_output não existiam → FieldError → 500 sempre);
        # DjangoJSONEncoder para datetime/Decimal de created_at/cost.
        steps = list(sessao.steps.values("turn", "action", "tool", "status", "cost", "created_at"))
        trace = list(
            sessao.trace_events.values(
                "turn", "tipo", "no", "detalhe", "custo", "duracao_ms", "created_at"
            )
        )

        return JsonResponse(
            {
                "status": "ok",
                "session_id": str(sessao.id),
                "resposta": historico[-1].get("content", "") if historico else "Sem resposta",
                "historico": historico,
                "steps": steps,
                "trace": trace,
            },
            encoder=DjangoJSONEncoder,
        )
    except Exception as e:
        logger.exception("Erro no chat teste com logs")
        return JsonResponse({"error": str(e)}, status=500)
