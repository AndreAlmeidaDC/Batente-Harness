# TRACE: 008-alta-coesao-baixo-acoplamento | Views de agendamento (tarefas rotineiras) do agent_designer. | sha256:b7bc657f
"""Views de agendamento (tarefas rotineiras) do agent_designer."""

import hashlib
import logging

from django.contrib import messages
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from agente_runtime.models import Agendamento, AgendamentoExecucao, AgentTemplate
from interface_no_code.permissoes_ui import (
    requerir_supervisor,
    scoped_templates,
)

logger = logging.getLogger(__name__)


@requerir_supervisor
def agendamentos_agente(request, template_id):
    """Tarefas rotineiras e historico de execucoes de um agente."""
    template = get_object_or_404(scoped_templates(request), pk=template_id)
    agendamentos = template.agendamentos.all()
    return render(
        request,
        "agent_designer/agendamentos.html",
        {
            "template": template,
            "agendamentos": agendamentos,
            "Agendamento": Agendamento,
            "horas": list(range(24)),
            "minutos": list(range(60)),
        },
    )


@requerir_supervisor
def agendamento_novo(request, template_id):
    """Cria uma tarefa rotineira para o agente (temporizador ou gatilho)."""
    from agente_runtime.agendamento import atualizar_proxima_execucao

    template = get_object_or_404(scoped_templates(request), pk=template_id)
    nome = request.POST.get("nome", "").strip()
    gatilho_tipo = request.POST.get("gatilho_tipo", "CRON")
    prompt = request.POST.get("prompt", "").strip()
    if not nome:
        messages.error(request, "Informe o nome da tarefa.")
        return redirect("interface_no_code:agendamentos_agente", template_id=template.id)
    if gatilho_tipo not in dict(Agendamento.GATILHO_TIPO):
        messages.error(request, "Tipo de gatilho invalido.")
        return redirect("interface_no_code:agendamentos_agente", template_id=template.id)

    dias_semana = request.POST.getlist("dias_semana") or ["1", "2", "3", "4", "5"]
    dias_validos = {d for d, _ in Agendamento.DIAS_SEMANA}
    dias_semana = [d for d in dias_semana if d in dias_validos] or ["1", "2", "3", "4", "5"]
    try:
        hora = int(request.POST.get("hora", "9"))
        minuto = int(request.POST.get("minuto", "0"))
        if not (0 <= hora <= 23 and 0 <= minuto <= 59):
            raise ValueError
    except ValueError:
        messages.error(request, "Horario invalido.")
        return redirect("interface_no_code:agendamentos_agente", template_id=template.id)

    gatilho_config = {}
    if gatilho_tipo == "EMAIL":
        gatilho_config = {
            "remetente_contem": request.POST.get("remetente_contem", "").strip(),
            "assunto_contem": request.POST.get("assunto_contem", "").strip(),
        }
    elif gatilho_tipo == "WEBHOOK":
        gatilho_config = {
            "url": request.POST.get("url_webhook", "").strip(),
        }

    agendamento = Agendamento.objects.create(
        agent_template=template,
        nome=nome,
        gatilho_tipo=gatilho_tipo,
        dias_semana=",".join(dias_semana),
        hora=hora,
        minuto=minuto,
        gatilho_config=gatilho_config,
        prompt=prompt,
        is_active=True,
    )
    atualizar_proxima_execucao(agendamento)
    messages.success(request, f"Tarefa '{nome}' criada.")
    return redirect("interface_no_code:agendamentos_agente", template_id=template.id)


@requerir_supervisor
def agendamento_status(request, template_id, agendamento_id):
    """Ativa/pausa uma tarefa rotineira."""
    from agente_runtime.agendamento import atualizar_proxima_execucao

    template = get_object_or_404(scoped_templates(request), pk=template_id)
    agendamento = get_object_or_404(Agendamento, pk=agendamento_id, agent_template=template)
    agendamento.is_active = not agendamento.is_active
    if agendamento.is_active:
        atualizar_proxima_execucao(agendamento)
    agendamento.save(update_fields=["is_active"])
    estado = "ativada" if agendamento.is_active else "pausada"
    messages.success(request, f"Tarefa '{agendamento.nome}' {estado}.")
    return redirect("interface_no_code:agendamentos_agente", template_id=template_id)


@requerir_supervisor
def agendamento_executar(request, template_id, agendamento_id):
    """Executa uma tarefa rotineira imediatamente (teste manual)."""
    from agente_runtime.agendamento import _executar_com_retry

    template = get_object_or_404(scoped_templates(request), pk=template_id)
    agendamento = get_object_or_404(Agendamento, pk=agendamento_id, agent_template=template)
    execucao = AgendamentoExecucao.objects.create(agendamento=agendamento, status="RUNNING")
    try:
        _executar_com_retry(agendamento, execucao, agora=timezone.now())
        messages.success(request, f"Tarefa '{agendamento.nome}' executada.")
    except Exception as exc:
        logger.exception("Falha ao executar tarefa %s", agendamento.nome)
        execucao.status = "FAILED"
        execucao.resultado = str(exc)
        messages.error(request, f"Falha na tarefa: {exc}")
    finally:
        execucao.terminada_em = timezone.now()
        execucao.save()
    return redirect("interface_no_code:agendamentos_agente", template_id=template_id)


@csrf_exempt
@require_POST
def webhook_gatilho(request: HttpRequest, template_id, agendamento_id) -> HttpResponse:
    """Endpoint de webhook para disparar tarefas por evento (EMAIL/WEBHOOK).

    Espera ``POST`` com corpo JSON ou form-encoded contendo os dados do evento
    (ex.: ``{"from": "...", "subject": "..."}`` para e-mail).
    Autentica via ``X-Webhook-Token`` header quando o agendamento tem
    ``webhook_token`` configurado.
    """
    template = get_object_or_404(AgentTemplate, pk=template_id)
    agendamento = get_object_or_404(Agendamento, pk=agendamento_id, agent_template=template)

    if agendamento.gatilho_tipo not in ("EMAIL", "WEBHOOK"):
        return JsonResponse(
            {"erro": f"Este agendamento nao aceita webhook (tipo={agendamento.gatilho_tipo})."},
            status=400,
        )

    # Autentica por token quando configurado.
    token = agendamento.webhook_token or ""
    if token:
        token_recebido = request.headers.get("X-Webhook-Token", "")
        if not token_recebido or not _seguro_igual(token_recebido, token):
            return JsonResponse({"erro": "Token de webhook invalido."}, status=401)

    # Extrai dados do evento.
    content_type = request.content_type or ""
    if "application/json" in content_type:
        try:
            import json

            evento = json.loads(request.body.decode("utf-8") or "{}")
        except (ValueError, UnicodeDecodeError):
            evento = {}
    else:
        evento = request.POST.dict()

    from agente_runtime.agendamento import executar_agendamentos_por_gatilho

    execucoes = executar_agendamentos_por_gatilho(agendamento.gatilho_tipo, config=evento)

    return JsonResponse(
        {
            "agendamento": agendamento.nome,
            "gatilho": agendamento.gatilho_tipo,
            "execucoes_disparadas": len(execucoes),
            "status": "ok" if execucoes else "nenhuma_correspondeu",
        }
    )


def _seguro_igual(a: str, b: str) -> bool:
    """Comparação de strings em tempo constante para evitar timing attack."""
    return hashlib.sha256(a.encode()).hexdigest() == hashlib.sha256(b.encode()).hexdigest()


@requerir_supervisor
def execucao_detalhe(request, template_id, execucao_id):
    """Detalhe de uma execucao de tarefa rotineira."""
    template = get_object_or_404(scoped_templates(request), pk=template_id)
    execucao = get_object_or_404(
        AgendamentoExecucao, pk=execucao_id, agendamento__agent_template=template
    )
    sessao = execucao.session
    steps = sessao.steps.all() if sessao else []
    trace = sessao.trace_events.all().order_by("turn", "created_at") if sessao else []
    custos = sessao.custos_recurso.all() if sessao else []
    historico = (sessao.state_data or {}).get("messages", []) if sessao else []

    duracao = None
    if execucao.iniciada_em and execucao.terminada_em:
        delta = execucao.terminada_em - execucao.iniciada_em
        duracao = int(delta.total_seconds())

    return render(
        request,
        "agent_designer/execucao_detalhe.html",
        {
            "template": template,
            "execucao": execucao,
            "sessao": sessao,
            "steps": steps,
            "trace": trace,
            "custos": custos,
            "historico": historico,
            "duracao": duracao,
        },
    )
