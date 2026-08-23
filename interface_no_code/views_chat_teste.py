"""Endpoint de teste síncrono para agente no designer."""

import json
import logging

from django.http import JsonResponse
from django.shortcuts import get_object_or_404

from agente_runtime.models import AgentTemplate, AgentSession
from interface_no_code.permissoes_ui import tenant_do, requerir_supervisor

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

        return JsonResponse({
            "status": "ok",
            "session_id": str(sessao.id),
            "resposta": ultima_resposta,
            "historico": historico,
            "life_status": template.life_status,
        })
    except Exception as e:
        logger.exception("Erro no chat teste")
        return JsonResponse({"error": str(e)}, status=500)


@requerir_supervisor
def chat_teste_logs(request, template_id):
    """Retorna logs detalhados de uma sessao de teste."""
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

        logs = []
        from agente_runtime.graph import montar_grafo
        graph = montar_grafo(template)

        result = graph.invoke({
            "messages": [{"role": "user", "content": mensagem}],
            "session_id": str(sessao.id),
            "employee_id": request.user.employee.id,
        })

        historico = result.get("messages", [])
        for msg in historico:
            logs.append({
                "role": msg.get("role", "unknown"),
                "content": msg.get("content", "")[:500],
                "tool_calls": msg.get("tool_calls"),
            })

        return JsonResponse({
            "status": "ok",
            "logs": logs,
            "resposta": historico[-1].get("content", "") if historico else "Sem resposta",
        })
    except Exception as e:
        logger.exception("Erro no chat teste com logs")
        return JsonResponse({"error": str(e)}, status=500)
