"""Views da interface no-code do Harness Base PME."""

import logging

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from agente_runtime.models import AgentSession, AgentTemplate
from billing_byok.models import Invoice, TenantByokConfig, TenantModelConfig
from interface_no_code.inbox import InboxDeAprovacao, PedidoNaoPendente
from interface_no_code.models import ApprovalRequest
from multi_tenant.models import Department, Employee

logger = logging.getLogger(__name__)


def registro(request):
    """Onboarding: cria a empresa (tenant) com plano, departamento e super admin."""
    from django.contrib.auth import login as login_usuario

    from interface_no_code.forms import OnboardingForm

    if request.user.is_authenticated:
        return redirect("interface_no_code:home")

    form = OnboardingForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.executar()
        login_usuario(request, user)
        messages.success(request, "Empresa criada. Bem-vindo ao Harness Base!")
        return redirect("interface_no_code:home")

    return render(request, "interface_no_code/registro.html", {"form": form})


@login_required
def home(request):
    """Dashboard do funcionário: resumo do tenant e dados reais de uso e atividades."""
    tenant = getattr(request, "tenant", None)
    if tenant is None:
        return render(request, "interface_no_code/erro_tenant.html", status=403)

    from datetime import timedelta
    from django.db.models import Sum, Count
    from django.utils import timezone
    from agente_runtime.models import CustoRecurso, SessionStep

    hoje = timezone.now().date()
    dias_semana_nomes = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]

    # Coletar dados dos últimos 7 dias
    dias_dados = []
    max_tokens_dia = 1  # Para evitar divisão por zero ao calcular altura das barras %

    for i in range(6, -1, -1):
        dia_dt = hoje - timedelta(days=i)
        nome_dia = dias_semana_nomes[dia_dt.weekday()]
        
        # Filtrar custos de LLM para o tenant no dia
        custos_dia = CustoRecurso.objects.filter(
            tenant=tenant,
            recurso="llm",
            created_at__date=dia_dt
        )

        tokens_gpt = custos_dia.filter(provedor__icontains="openai").aggregate(s=Sum("quantidade"))["s"] or 0
        tokens_claude = custos_dia.filter(provedor__icontains="anthropic").aggregate(s=Sum("quantidade"))["s"] or 0
        
        # Outros provedores caso existam (ex: google, etc.)
        tokens_outros = custos_dia.exclude(provedor__icontains="openai").exclude(provedor__icontains="anthropic").aggregate(s=Sum("quantidade"))["s"] or 0
        tokens_gpt += tokens_outros

        total_dia = float(tokens_gpt + tokens_claude)
        if total_dia > max_tokens_dia:
            max_tokens_dia = total_dia

        dias_dados.append({
            "dia": nome_dia,
            "data": dia_dt.strftime("%d/%m"),
            "gpt": float(tokens_gpt),
            "claude": float(tokens_claude),
            "total": total_dia
        })

    # Calcular porcentagens relativas de altura para as barras do gráfico (máximo 80% de altura útil)
    for item in dias_dados:
        if max_tokens_dia > 0 and item["total"] > 0:
            altura_total_pct = min(80.0, (item["total"] / max_tokens_dia) * 80.0)
            proporcao_gpt = item["gpt"] / item["total"] if item["total"] > 0 else 0
            proporcao_claude = item["claude"] / item["total"] if item["total"] > 0 else 0
            item["pct_gpt"] = round(altura_total_pct * proporcao_gpt, 1)
            item["pct_claude"] = round(altura_total_pct * proporcao_claude, 1)
        else:
            item["pct_gpt"] = 0
            item["pct_claude"] = 0

    # Atividades recentes reais: ultimos passos de sessões e pedidos de aprovação
    atividades_recentes = []
    
    # Passos de sessão executados recentes
    passos = (
        SessionStep.objects.filter(session__employee__department__tenant=tenant)
        .select_related("session__agent_template", "session__employee")
        .order_by("-created_at")[:10]
    )
    for p in passos:
        atividades_recentes.append({
            "tipo": "step",
            "agente": p.session.agent_template.name,
            "descricao": f"executou ação '{p.action}'" + (f" ({p.tool})" if p.tool else ""),
            "criado_em": p.created_at,
            "status": p.status,
        })

    # Pedidos de aprovação recentes
    aprovacoes = (
        ApprovalRequest.objects.filter(employee__department__tenant=tenant)
        .select_related("session__agent_template")
        .order_by("-decided_at", "-id")[:10]
    )
    for a in aprovacoes:
        desc_status = "aguarda aprovação" if a.status == "PENDING" else f"pedido {a.get_status_display().lower()}"
        atividades_recentes.append({
            "tipo": "approval",
            "agente": a.session.agent_template.name,
            "descricao": f"{a.action_description} ({desc_status}).",
            "criado_em": a.decided_at or a.session.created_at,
            "status": a.status,
            "is_pending": a.status == "PENDING",
        })

    # Ordenar atividades por data de criação decrescente
    atividades_recentes.sort(key=lambda x: x["criado_em"], reverse=True)
    atividades_recentes = atividades_recentes[:5]

    context = {
        "tenant": tenant,
        "agentes": AgentTemplate.objects.filter(department__tenant=tenant).count(),
        "sessoes": AgentSession.objects.filter(
            employee__department__tenant=tenant, employee=request.user.employee
        ).count(),
        "pendentes": ApprovalRequest.objects.filter(
            employee=request.user.employee, status="PENDING"
        ).count(),
        "dias_dados": dias_dados,
        "max_tokens_label": f"{int(max_tokens_dia):,}" if max_tokens_dia > 1 else "100",
        "meio_tokens_label": f"{int(max_tokens_dia / 2):,}" if max_tokens_dia > 1 else "50",
        "atividades_recentes": atividades_recentes,
    }
    return render(request, "interface_no_code/home.html", context)


@login_required
def designer(request):
    """Página do designer no-code para criar templates de agente."""
    tenant = getattr(request, "tenant", None)
    if tenant is None:
        return render(request, "interface_no_code/erro_tenant.html", status=403)

    templates = AgentTemplate.objects.filter(department__tenant=tenant).select_related(
        "department", "model_config"
    )
    funcionarios = (
        Employee.objects.filter(department__tenant=tenant)
        .select_related("user", "department")
        .order_by("department__name", "user__first_name")
    )
    departamentos = Department.objects.filter(tenant=tenant).order_by("name")
    return render(
        request,
        "interface_no_code/designer.html",
        {
            "templates": templates,
            "funcionarios": funcionarios,
            "departamentos": departamentos,
        },
    )


@login_required
def criar_agente_wizard(request):
    """Wizard de 4 etapas para criar um agente."""
    tenant = getattr(request, "tenant", None)
    if tenant is None:
        return render(request, "interface_no_code/erro_tenant.html", status=403)

    employee = request.user.employee
    departamentos = Department.objects.filter(tenant=tenant)
    employees = Employee.objects.filter(department__tenant=tenant)
    from mcp_hub.models import McpServerConnector
    from ferramentas.models import RestToolConfig
    ferramentas = McpServerConnector.objects.filter(tenant=tenant, is_active=True)
    rest_tools = RestToolConfig.objects.filter(tenant=tenant, is_active=True)
    from skills.models import Skill
    from skills.views import scoped_skills
    skills = scoped_skills(request).order_by("categoria", "nome")

    if request.method == "POST":
        nome = request.POST.get("nome", "").strip()
        if not nome:
            messages.error(request, "Informe o nome do agente.")
            return redirect("interface_no_code:criar_agente_wizard")

        cargo = request.POST.get("cargo", "").strip()
        persona = request.POST.get("persona_prompt", "")
        department_id = request.POST.get("department_id", "")
        dono_id = request.POST.get("employee_id", "")

        departamento = employee.department
        if department_id:
            departamento = Department.objects.filter(tenant=tenant, pk=department_id).first() or departamento

        dono = None
        if dono_id:
            dono = Employee.objects.filter(department__tenant=tenant, pk=dono_id).first()

        # Hiperparametros
        temperature = float(request.POST.get("temperature", 0.7))
        top_p = float(request.POST.get("top_p", 1.0))
        max_tokens = int(request.POST.get("max_tokens", 4096))
        frequency_penalty = float(request.POST.get("frequency_penalty", 0.0))
        presence_penalty = float(request.POST.get("presence_penalty", 0.0))

        template = AgentTemplate.objects.create(
            department=departamento,
            name=nome,
            role=cargo,
            employee=dono,
            persona_prompt=persona,
            created_by=employee,
            life_status="RASCUNHO",
            temperature=temperature,
            top_p=top_p,
            max_tokens=max_tokens,
            frequency_penalty=frequency_penalty,
            presence_penalty=presence_penalty,
        )

        # Vincular MCP servers selecionados
        mcp_ids = request.POST.getlist("mcp_servers")
        if mcp_ids:
            template.mcp_servers.set(mcp_ids)

        # Vincular skills selecionadas
        skill_ids = request.POST.getlist("skills")
        if skill_ids:
            from skills.models import AgentSkill
            for skill_id in skill_ids:
                AgentSkill.objects.create(
                    agent_template=template,
                    skill_id=skill_id,
                    ativa=True,
                )

        messages.success(request, f"Agente '{nome}' criado como rascunho.")
        return redirect("interface_no_code:designer")

    return render(request, "interface_no_code/designer/wizard_novo_agente.html", {
        "departamentos": departamentos,
        "employees": employees,
        "ferramentas": ferramentas,
        "skills": skills,
        "rest_tools": rest_tools,
    })


@login_required
@require_http_methods(["POST"])
def compilar_skill(request, template_id):
    """Compila o SKILL.md do designer em um AgentSpec validado e o persiste.

    Legado: mantém compatibilidade com textarea inline do designer.
    Para o novo fluxo, usar skill_compilar em views_skills.py.
    """
    from agente_runtime.especificacao.skill_parser import SkillInvalida, parsear_skill
    from skills.business import persistir_compilacao

    template = get_object_or_404(AgentTemplate, pk=template_id)
    skill_markdown = request.POST.get("skill_markdown", "").strip()
    if not skill_markdown:
        messages.error(request, "SKILL.md vazio.")
        return redirect("interface_no_code:designer")

    try:
        from pathlib import Path
        spec = parsear_skill(_caminho_temporario(skill_markdown))
    except SkillInvalida as exc:
        messages.error(request, f"SKILL.md inválido: {exc}")
        return redirect("interface_no_code:designer")

    persistir_compilacao(template, spec)
    messages.success(request, f"SKILL '{spec.nome}' compilado e validado ({spec.blueprint}).")
    return redirect("interface_no_code:designer")


def _caminho_temporario(texto: str):
    """Converte o markdown do formulário em um Path temporário para o parser."""
    import tempfile
    from pathlib import Path

    arquivo = tempfile.NamedTemporaryFile("w", suffix=".md", encoding="utf-8", delete=False)
    arquivo.write(texto)
    arquivo.close()
    return Path(arquivo.name)


@login_required
@require_http_methods(["GET", "POST"])
def chat_agente(request, session_id=None):
    """Página de chat do funcionário com o agente (envia mensagem ao runtime)."""
    from agente_runtime.tasks import executar_sessao

    tenant = getattr(request, "tenant", None)
    if tenant is None:
        return render(request, "interface_no_code/erro_tenant.html", status=403)

    if request.method == "POST" and session_id:
        mensagem = request.POST.get("mensagem", "").strip()
        if mensagem:
            executar_sessao.delay(str(session_id), mensagem)
        return redirect("interface_no_code:chat_agente_sessao", session_id=session_id)

    agentes = AgentTemplate.objects.filter(
        department__tenant=tenant, department=request.user.employee.department
    )
    sessions = AgentSession.objects.filter(
        employee__department__tenant=tenant, employee=request.user.employee
    ).order_by("-created_at")
    active = sessions.filter(pk=session_id).first() if session_id else None
    config = TenantByokConfig.objects.filter(tenant=tenant).first()
    return render(
        request,
        "interface_no_code/chat_agente.html",
        {
            "sessions": sessions,
            "active_session": active,
            "agentes": agentes,
            "historico": (active.state_data or {}).get("messages", []) if active else [],
            "ia_nao_conectada": config is None or not (
                config.byok_api_key_vault_ref or config.platform_api_key_vault_ref
            ),
        },
    )


@login_required
@require_http_methods(["POST"])
def nova_sessao(request):
    """Inicia uma sessão com um agente e a primeira mensagem do usuário."""
    from agente_runtime.models import AgentSession
    from agente_runtime.tasks import executar_sessao

    template_id = request.POST.get("agente_id")
    mensagem = request.POST.get("mensagem", "").strip()
    template = get_object_or_404(
        AgentTemplate,
        pk=template_id,
        department=request.user.employee.department,
    )
    sessao = AgentSession.objects.create(
        agent_template=template,
        employee=request.user.employee,
        max_turns=template.spec_json.get("limites", {}).get("max_turns", 15)
        if template.spec_json
        else 15,
    )
    if mensagem:
        executar_sessao.delay(str(sessao.id), mensagem)
    return redirect("interface_no_code:chat_agente_sessao", session_id=sessao.id)


@login_required
def inbox_aprovacao(request):
    """Inbox de pedidos de aprovação pendentes do funcionário."""
    pendentes = InboxDeAprovacao.pendentes_do_funcionario(request.user.employee.id)
    return render(request, "interface_no_code/inbox.html", {"pendentes": pendentes})


@login_required
@require_http_methods(["POST"])
def decidir_aprovacao(request, request_id, acao):
    """Executa Aprovar/Editar/Rejeitar no pedido."""
    inbox = InboxDeAprovacao()
    try:
        if acao == "aprovar":
            inbox.aprovar(request_id)
        elif acao == "rejeitar":
            inbox.rejeitar(request_id, request.POST.get("feedback", ""))
        elif acao == "editar":
            inbox.editar(request_id, {"novo_payload": request.POST.get("novo_payload", "")})
    except PedidoNaoPendente:
        logger.warning("Tentativa de decidir pedido já decidido: %s", request_id)
    return redirect("interface_no_code:inbox_aprovacao")


@login_required
def relatorio_sessao(request, session_id):
    """Relatório final da sessão (rastreio, passos, custo, decisões)."""
    sessao = get_object_or_404(
        AgentSession,
        pk=session_id,
        employee=request.user.employee,
    )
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


@login_required
def billing_hub(request):
    """Billing Hub e Painel BYOK com medidor de cotas."""
    tenant = getattr(request, "tenant", None)
    if tenant is None:
        return render(request, "interface_no_code/erro_tenant.html", status=403)
    config = TenantByokConfig.objects.filter(tenant=tenant).first()
    return render(
        request,
        "interface_no_code/billing_hub.html",
        {
            "config": config,
            "modelos": TenantModelConfig.objects.filter(tenant=tenant),
            "faturas": Invoice.objects.filter(tenant=tenant).order_by("-billing_period_start")[:5],
        },
    )