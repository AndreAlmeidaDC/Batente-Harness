"""Views extras do designer: edicao do agente, mudanca de ciclo de vida,
auditoria por agente e automacao (agendamentos).
"""

import logging

from django.contrib import messages
from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from agente_runtime.models import AgentSession, AgentTraceEvent, CustoRecurso
from mcp_hub.models import McpServerConnector
from ferramentas.models import RestToolConfig
from interface_no_code.forms import AgenteForm
from interface_no_code.permissoes_ui import (
    departamento_do,
    requerir_supervisor,
    scoped_templates,
    tenant_do,
)
from skills.models import AgentSkill, Skill

logger = logging.getLogger(__name__)


@requerir_supervisor
def editar_agente(request, template_id):
    """Edita prompt, ferramentas, modelo LLM, hiperparametros, MCP e skills de um template."""
    tenant = tenant_do(request)
    depto = departamento_do(request)
    template = get_object_or_404(scoped_templates(request), pk=template_id)

    form = AgenteForm(request.POST or None, instance=template, tenant=tenant)

    mcp_servers = McpServerConnector.objects.filter(tenant=tenant, is_active=True)
    rest_tools = RestToolConfig.objects.filter(tenant=tenant, is_active=True)
    all_skills = Skill.objects.filter(tenant=tenant).order_by("categoria", "nome")
    mcp_ids_selecionados = set(template.mcp_servers.values_list("id", flat=True))
    skills_selecionadas = set(
        AgentSkill.objects.filter(agent_template=template, ativa=True).values_list("skill_id", flat=True)
    )

    if request.method == "POST" and form.is_valid():
        form.save()

        mcp_novos = request.POST.getlist("mcp_servers")
        template.mcp_servers.set(mcp_novos)

        skills_novas = request.POST.getlist("skills")
        AgentSkill.objects.filter(agent_template=template).delete()
        for skill_id in skills_novas:
            AgentSkill.objects.create(
                agent_template=template,
                skill_id=skill_id,
                ativa=True,
            )

        messages.success(request, f"Agente '{template.name}' atualizado.")
        return redirect("interface_no_code:designer")

    return render(
        request,
        "interface_no_code/designer/agente_form.html",
        {
            "form": form,
            "template": template,
            "mcp_servers": mcp_servers,
            "rest_tools": rest_tools,
            "all_skills": all_skills,
            "mcp_ids_selecionados": mcp_ids_selecionados,
            "skills_selecionadas": skills_selecionadas,
        },
    )


@requerir_supervisor
def auditoria_agente(request, template_id):
    """Auditoria por agente: trace, custos, segurança e tool calls (T042)."""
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
        custos.values("recurso").annotate(total=Sum("custo"), quantidade=Sum("quantidade")).order_by("-total")
    )

    from ferramentas.models import ToolCallLog

    tool_calls = ToolCallLog.objects.filter(session__in=sessoes_ids)
    seguranca = trace_base.filter(tipo__in=["gate", "aprovacao", "verificacao"]).order_by("-created_at")[:100]
    aprovacoes_pendentes = sessoes.filter(status="WAITING_FOR_APPROVAL").count()

    return render(
        request,
        "interface_no_code/designer/auditoria.html",
        {
            "template": template,
            "sessoes": sessoes,
            "trace": trace,
            "custos_por_recurso": custos_por_recurso,
            "custo_total": custo_total,
            "tool_calls": tool_calls,
            "seguranca": seguranca,
            "aprovacoes_pendentes": aprovacoes_pendentes,
        },
    )


@requerir_supervisor
def agendamentos_agente(request, template_id):
    """Tarefas rotineiras e histórico de execuções de um agente (T044)."""
    from agente_runtime.models import Agendamento

    template = get_object_or_404(scoped_templates(request), pk=template_id)
    agendamentos = template.agendamentos.all()
    return render(
        request,
        "interface_no_code/designer/agendamentos.html",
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
        messages.error(request, "Tipo de gatilho inválido.")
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
        messages.error(request, "Horário inválido.")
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

    agendamento = get_object_or_404(
        Agendamento, pk=agendamento_id, agent_template_id=template_id
    )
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

    agendamento = get_object_or_404(
        Agendamento, pk=agendamento_id, agent_template_id=template_id
    )
    execucao = AgendamentoExecucao.objects.create(
        agendamento=agendamento, status="RUNNING"
    )
    try:
        _rodar(agendamento, execucao)
        messages.success(request, f"Tarefa '{agendamento.nome}' executada.")
    except Exception as exc:  # noqa: BLE001
        logger.exception("Falha ao executar tarefa %s", agendamento.nome)
        execucao.status = "FAILED"
        execucao.resultado = str(exc)
        messages.error(request, f"Falha na tarefa: {exc}")
    finally:
        execucao.terminada_em = timezone.now()
        execucao.save()
    return redirect("interface_no_code:agendamentos_agente", template_id=template_id)


@requerir_supervisor
def status_agente(request, template_id, acao):
    """Transição de ciclo de vida: ativar / pausar / desativar."""
    template = get_object_or_404(scoped_templates(request), pk=template_id)
    transicoes = {"ativar": template.ativar, "pausar": template.pausar, "desativar": template.desativar}
    if acao not in transicoes:
        messages.error(request, "Ação inválida.")
        return redirect("interface_no_code:designer")
    transicoes[acao]()
    messages.success(request, f"Agente '{template.name}' {acao.lower()}.")
    return redirect("interface_no_code:designer")