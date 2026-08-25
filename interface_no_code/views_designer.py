"""Views extras do designer: edicao do agente, mudanca de ciclo de vida,
auditoria por agente e automacao (agendamentos).
"""

import logging

from django.contrib import messages
from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from agente_runtime.models import AgentSession, AgentTraceEvent, CustoRecurso
from billing_byok.models import TenantModelConfig
from ferramentas.models import RestToolConfig
from interface_no_code.forms import AgenteForm
from interface_no_code.permissoes_ui import (
    departamento_do,
    requerir_supervisor,
    scoped_templates,
    tenant_do,
)
from multi_tenant.models import Department, Employee
from mcp_hub.models import McpServerConnector
from skills.models import AgentSkill, Skill

logger = logging.getLogger(__name__)


@requerir_supervisor
def editar_agente(request, template_id):
    """Edita agente humanizado: DNA, voz, departamento, modelo, hiperparametros, MCP e skills."""
    tenant = tenant_do(request)
    depto = departamento_do(request)
    template = get_object_or_404(scoped_templates(request), pk=template_id)

    departamentos = Department.objects.filter(tenant=tenant)
    employees = Employee.objects.filter(department__tenant=tenant)
    ferramentas = McpServerConnector.objects.filter(tenant=tenant, is_active=True)
    rest_tools = RestToolConfig.objects.filter(tenant=tenant, is_active=True)
    from skills.views import scoped_skills
    skills = scoped_skills(request).order_by("categoria", "nome")
    llm_configs = TenantModelConfig.objects.filter(tenant=tenant)

    mcp_server_ids = set(template.mcp_servers.values_list("id", flat=True))
    skill_ids = set(
        AgentSkill.objects.filter(agent_template=template, ativa=True).values_list("skill_id", flat=True)
    )

    # Extrair DNA dos sliders a partir do persona_prompt (best effort)
    dna_formal = 70
    dna_analitico = 40
    dna_direto = 85
    amostra_voz = ""
    persona = template.persona_prompt or ""
    if "linguagem formal" in persona.lower():
        dna_formal = 90
    elif "linguagem casual" in persona.lower():
        dna_formal = 10
    elif "semi-formal" in persona.lower():
        dna_formal = 50

    if "analitico" in persona.lower():
        dna_analitico = 85
    elif "criativo" in persona.lower():
        dna_analitico = 15
    elif "equilibra analise" in persona.lower():
        dna_analitico = 50

    if "direto e objetivo" in persona.lower():
        dna_direto = 90
    elif "empatico" in persona.lower():
        dna_direto = 10
    elif "equilibrado entre direto" in persona.lower():
        dna_direto = 50

    # Extrair amostra de voz
    if "Exemplos do seu estilo de comunicacao:" in persona:
        parts = persona.split("Exemplos do seu estilo de comunicacao:")
        if len(parts) > 1:
            amostra_voz = parts[1].strip()

    # Extrair tool_allowlist como IDs
    tool_allowlist_ids = set(template.tool_allowlist) if template.tool_allowlist else set()
    rag_camadas = template.rag_camadas or []

    if request.method == "POST":
        nome = request.POST.get("nome", "").strip()
        if not nome:
            messages.error(request, "Informe o nome do agente.")
            return redirect("interface_no_code:editar_agente", template_id=template.id)

        cargo = request.POST.get("cargo", "").strip()
        objetivos = request.POST.get("objetivos", "").strip()
        department_id = request.POST.get("department_id", "")
        dono_id = request.POST.get("employee_id", "")

        departamento = template.department
        if department_id:
            departamento = Department.objects.filter(tenant=tenant, pk=department_id).first() or departamento

        dono = template.employee
        if dono_id:
            dono = Employee.objects.filter(department__tenant=tenant, pk=dono_id).first()

        # Hiperparametros
        temperature = float(request.POST.get("temperature", 0.7))
        top_p = float(request.POST.get("top_p", 1.0))
        max_tokens = int(request.POST.get("max_tokens", 4096))
        frequency_penalty = float(request.POST.get("frequency_penalty", 0.0))
        presence_penalty = float(request.POST.get("presence_penalty", 0.0))

        # DNA + voz -> persona_prompt
        dna_formal_new = request.POST.get("dna_formal", "70")
        dna_analitico_new = request.POST.get("dna_analitico", "40")
        dna_direto_new = request.POST.get("dna_direto", "85")
        amostra_voz_new = request.POST.get("amostra_voz", "").strip()

        persona_parts = []
        formal = int(dna_formal_new) if dna_formal_new.isdigit() else 70
        analitico = int(dna_analitico_new) if dna_analitico_new.isdigit() else 40
        direto = int(dna_direto_new) if dna_direto_new.isdigit() else 85

        if formal >= 70:
            persona_parts.append("Voce usa linguagem formal e profissional.")
        elif formal <= 30:
            persona_parts.append("Voce usa linguagem casual e amigavel.")
        else:
            persona_parts.append("Voce usa linguagem semi-formal, acessivel mas profissional.")

        if analitico >= 70:
            persona_parts.append("Voce e analitico, orientado a dados e fatos.")
        elif analitico <= 30:
            persona_parts.append("Voce e criativo, imaginativo e inovador.")
        else:
            persona_parts.append("Voce equilibra analise e criatividade.")

        if direto >= 70:
            persona_parts.append("Voce e direto e objetivo nas respostas.")
        elif direto <= 30:
            persona_parts.append("Voce e empatico e atencioso nas interacoes.")
        else:
            persona_parts.append("Voce e equilibrado entre direto e empatico.")

        if amostra_voz_new:
            persona_parts.append(f"\nExemplos do seu estilo de comunicacao:\n{amostra_voz_new}")

        persona_manual = request.POST.get("persona_prompt", "").strip()
        if persona_manual:
            persona_parts.append(persona_manual)

        persona = "\n".join(persona_parts)

        # Ferramentas permitidas (REST tool IDs)
        tool_allowlist = request.POST.getlist("tool_allowlist")

        # Conhecimento
        rag_camadas = request.POST.getlist("rag_camadas")
        skill_markdown_file = request.POST.get("skill_markdown_file", "").strip()
        blueprint = request.POST.get("blueprint", "react_loop")

        # Modelo LLM
        model_config_id = request.POST.get("model_config_id", "")
        model_config = template.model_config
        if model_config_id:
            model_config = TenantModelConfig.objects.filter(tenant=tenant, pk=model_config_id).first()

        # Atualizar template
        template.name = nome
        template.role = cargo
        template.objetivos = objetivos
        template.department = departamento
        template.employee = dono
        template.persona_prompt = persona
        template.tool_allowlist = tool_allowlist
        template.rag_camadas = rag_camadas
        template.skill_markdown_file = skill_markdown_file
        template.blueprint = blueprint
        template.model_config = model_config
        template.temperature = temperature
        template.top_p = top_p
        template.max_tokens = max_tokens
        template.frequency_penalty = frequency_penalty
        template.presence_penalty = presence_penalty
        template.save()

        # MCP servers
        mcp_novos = request.POST.getlist("mcp_servers")
        template.mcp_servers.set(mcp_novos)

        # Skills
        skills_novas = request.POST.getlist("skills")
        AgentSkill.objects.filter(agent_template=template).delete()
        for skill_id in skills_novas:
            AgentSkill.objects.create(
                agent_template=template,
                skill_id=skill_id,
                ativa=True,
            )

        messages.success(request, f"Agente '{nome}' atualizado.")
        return redirect("interface_no_code:designer")

    return render(
        request,
        "interface_no_code/designer/editar_agente.html",
        {
            "template": template,
            "departamentos": departamentos,
            "employees": employees,
            "ferramentas": ferramentas,
            "skills": skills,
            "rest_tools": rest_tools,
            "llm_configs": llm_configs,
            "mcp_server_ids": mcp_server_ids,
            "skill_ids": skill_ids,
            "tool_allowlist_ids": tool_allowlist_ids,
            "rag_camadas": rag_camadas,
            "dna_formal": dna_formal,
            "dna_analitico": dna_analitico,
            "dna_direto": dna_direto,
            "amostra_voz": amostra_voz,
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
        "interface_no_code/designer/auditoria.html",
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