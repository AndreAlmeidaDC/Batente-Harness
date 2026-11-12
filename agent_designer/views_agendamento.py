# TRACE: 008-alta-coesao-baixo-acoplamento | Views de agendamento (tarefas rotineiras) do agent_designer. | sha256:efef5035
"""Views de agendamento (tarefas rotineiras) do agent_designer."""

import logging

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from agente_runtime.models import AgentTemplate
from interface_no_code.permissoes_ui import (
    requerir_supervisor,
    scoped_templates,
)

logger = logging.getLogger(__name__)


@requerir_supervisor
def agendamentos_agente(request, template_id):
    """Tarefas rotineiras e historico de execucoes de um agente."""
    from agente_runtime.models import Agendamento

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
    from agente_runtime.models import Agendamento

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
    from agente_runtime.models import Agendamento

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
    from agente_runtime.agendamento import _rodar
    from agente_runtime.models import Agendamento, AgendamentoExecucao

    template = get_object_or_404(scoped_templates(request), pk=template_id)
    agendamento = get_object_or_404(Agendamento, pk=agendamento_id, agent_template=template)
    execucao = AgendamentoExecucao.objects.create(agendamento=agendamento, status="RUNNING")
    try:
        _rodar(agendamento, execucao)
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


@requerir_supervisor
def execucao_detalhe(request, template_id, execucao_id):
    """Detalhe de uma execucao de tarefa rotineira."""
    from agente_runtime.models import AgendamentoExecucao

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
