"""Views da interface no-code do Harness Base PME."""

import json
import logging

from types import SimpleNamespace

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from agente_runtime.models import AgentSession, AgentTemplate
from billing_byok.models import Invoice, TenantByokConfig, TenantModelConfig
from interface_no_code.inbox import InboxDeAprovacao, PedidoNaoPendente
from interface_no_code.models import ApprovalRequest
from multi_tenant.models import Department, Employee, ExecutionRequest
from multi_tenant.services import ExecutionBroker
from django.db.models import Count, Q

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
@require_http_methods(["POST"])
def melhorar_texto(request):
    """Endpoint para melhorar texto usando o LLM do tenant."""
    tenant = getattr(request, "tenant", None)
    if tenant is None:
        return JsonResponse({"error": "Tenant nao resolvido"}, status=403)

    texto = request.POST.get("texto", "").strip()
    campo = request.POST.get("campo", "objetivos")

    if not texto:
        return JsonResponse({"error": "Texto vazio"}, status=400)

    prompts = {
        "objetivos": (
            "Melhore o texto a seguir para ser uma descricao clara e objetiva "
            "dos objetivos de um agente de IA. Mantenha o significado original, "
            "mas melhore: gramatica, clareza, concisao. "
            "Retorne APENAS o texto melhorado, sem explicacoes.\n\nTexto:"
        ),
        "amostra_voz": (
            "Analise a amostra de tom de voz abaixo e sugira uma versao "
            "melhorada, mais profissional e consistente. "
            "Retorne APENAS o texto melhorado, sem explicacoes.\n\nTexto:"
        ),
        "cargo": (
            "Melhore o titulo/cargo abaixo para ser mais profissional e descritivo. "
            "Retorne APENAS o texto melhorado, sem explicacoes.\n\nTexto:"
        ),
    }

    prompt_base = prompts.get(campo, prompts["objetivos"])

    try:
        from billing_byok.services.roteador import RoteadorLLM, RoteamentoError

        roteador = RoteadorLLM()
        resultado = roteador.chamar(
            tenant_id=str(tenant.id),
            messages=[
                {"role": "system", "content": prompt_base},
                {"role": "user", "content": texto},
            ],
            max_tokens=2048,
        )
        return JsonResponse({
            "texto_melhorado": resultado["content"],
            "tokens": resultado.get("usage", {}),
        })
    except RoteamentoError as exc:
        return JsonResponse({"error": str(exc)}, status=502)
    except Exception as exc:
        logger.exception("Erro ao melhorar texto via LLM")
        return JsonResponse({"error": f"Erro interno: {exc}"}, status=500)


@login_required
@require_http_methods(["GET"])
def listar_conhecimento(request):
    """Lista documentos RAG disponiveis para o tenant/departamento/agente."""
    tenant = getattr(request, "tenant", None)
    if tenant is None:
        return JsonResponse({"error": "Tenant nao resolvido"}, status=403)

    escopo = request.GET.get("escopo", "empresa")
    department_id = request.GET.get("department_id")
    agent_template_id = request.GET.get("agent_template_id")

    from rag.models import RagDocumento

    qs = RagDocumento.objects.filter(status="INDEXED")

    if escopo == "empresa":
        qs = qs.filter(tenant=tenant, escopo="empresa")
    elif escopo == "departamento" and department_id:
        qs = qs.filter(department_id=department_id, escopo="departamento")
    elif escopo == "agente" and agent_template_id:
        qs = qs.filter(agent_template_id=agent_template_id, escopo="agente")
    else:
        qs = qs.none()

    docs = list(qs.values("id", "document_name", "mime_type", "chunk_total", "created_at")[:50])
    return JsonResponse({"documentos": docs})


@login_required
@require_http_methods(["POST"])
def upload_conhecimento(request):
    """Upload de documento para o RAG."""
    tenant = getattr(request, "tenant", None)
    if tenant is None:
        return JsonResponse({"error": "Tenant nao resolvido"}, status=403)

    arquivo = request.FILES.get("arquivo")
    escopo = request.POST.get("escopo", "empresa")
    department_id = request.POST.get("department_id")
    agent_template_id = request.POST.get("agent_template_id")

    if not arquivo:
        return JsonResponse({"error": "Nenhum arquivo enviado"}, status=400)

    from rag.models import RagDocumento

    kwargs = {
        "escopo": escopo,
        "tenant": tenant,
        "document_name": arquivo.name,
        "mime_type": arquivo.content_type or "",
    }
    if escopo == "departamento" and department_id:
        kwargs["department_id"] = department_id
    elif escopo == "agente" and agent_template_id:
        kwargs["agent_template_id"] = agent_template_id

    doc = RagDocumento.objects.create(**kwargs)

    return JsonResponse({
        "id": str(doc.id),
        "document_name": doc.document_name,
        "status": doc.status,
    })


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

    pendentes_execucao = ExecutionRequest.objects.filter(
        tenant=tenant,
        department=request.user.employee.department,
        status="pending_policy",
        approval_required=True,
    ).count()

    context = {
        "tenant": tenant,
        "agentes": AgentTemplate.objects.filter(department__tenant=tenant).count(),
        "sessoes": AgentSession.objects.filter(
            employee__department__tenant=tenant, employee=request.user.employee
        ).count(),
        "pendentes": (
            ApprovalRequest.objects.filter(
                employee=request.user.employee, status="PENDING"
            ).count()
            + pendentes_execucao
        ),
        "dias_dados": dias_dados,
        "max_tokens_label": f"{int(max_tokens_dia):,}" if max_tokens_dia > 1 else "100",
        "meio_tokens_label": f"{int(max_tokens_dia / 2):,}" if max_tokens_dia > 1 else "50",
        "atividades_recentes": atividades_recentes,
    }
    return render(request, "interface_no_code/home.html", context)


@login_required
def sequence(request):
    """Minimal sequential UX page to guide upgrades and approvals in steps."""
    steps = [
        {"id": "validar_sidebar", "title": "Validar sidebar e links", "status": "done"},
        {"id": "ux_sequencial", "title": "Implementar UX sequencial", "status": "pending"},
        {"id": "testes_regressao", "title": "Executar testes de regressão", "status": "pending"},
    ]
    return render(request, "interface_no_code/sequence.html", {"steps": steps})


@login_required
def painel_executivo(request):
    """Painel executivo por departamento e recurso com agregações de risco e fila."""
    tenant = getattr(request, "tenant", None)
    if tenant is None:
        return render(request, "interface_no_code/erro_tenant.html", status=403)

    # Agregacao por departamento
    departamentos = (
        ExecutionRequest.objects.filter(tenant=tenant)
        .values("department__id", "department__name")
        .annotate(
            total=Count("id"),
            pending=Count("id", filter=Q(status="pending_policy")),
            high_risk=Count("id", filter=Q(risk_level="high")),
            critical_risk=Count("id", filter=Q(risk_level="critical")),
        )
        .order_by("-pending")
    )

    # Top recursos com pedidos pendentes
    recursos = (
        ExecutionRequest.objects.filter(tenant=tenant)
        .values("resource_scope__id", "resource_scope__name")
        .annotate(pending=Count("id", filter=Q(status="pending_policy")))
        .order_by("-pending")[:10]
    )

    return render(request, "interface_no_code/painel_executivo.html", {
        "departamentos": list(departamentos),
        "recursos": list(recursos),
    })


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
    """Wizard para criar um agente humanizado."""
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
    from billing_byok.models import TenantModelConfig
    llm_configs = TenantModelConfig.objects.filter(tenant=tenant)

    if request.method == "POST":
        nome = request.POST.get("nome", "").strip()
        if not nome:
            messages.error(request, "Informe o nome do agente.")
            return redirect("interface_no_code:criar_agente_wizard")

        cargo = request.POST.get("cargo", "").strip()
        objetivos = request.POST.get("objetivos", "").strip()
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

        # DNA da personalidade + amostra de voz -> persona_prompt
        dna_formal = request.POST.get("dna_formal", "70")
        dna_analitico = request.POST.get("dna_analitico", "40")
        dna_direto = request.POST.get("dna_direto", "85")
        amostra_voz = request.POST.get("amostra_voz", "").strip()

        persona_parts = []
        # Estilo baseado no DNA
        formal = int(dna_formal) if dna_formal.isdigit() else 70
        analitico = int(dna_analitico) if dna_analitico.isdigit() else 40
        direto = int(dna_direto) if dna_direto.isdigit() else 85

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

        if amostra_voz:
            persona_parts.append(f"\nExemplos do seu estilo de comunicacao:\n{amostra_voz}")

        # Campo manual de persona (se preenchido, adiciona)
        persona_manual = request.POST.get("persona_prompt", "").strip()
        if persona_manual:
            persona_parts.append(persona_manual)

        persona = "\n".join(persona_parts)

        # Ferramentas permitidas (REST tool IDs como checkboxes)
        tool_allowlist = request.POST.getlist("tool_allowlist")

        # Conhecimento do agente
        rag_camadas = request.POST.getlist("rag_camadas")
        skill_markdown_file = request.POST.get("skill_markdown_file", "").strip()
        blueprint = request.POST.get("blueprint", "react_loop")

        # Modelo LLM
        model_config_id = request.POST.get("model_config_id", "")
        model_config = None
        if model_config_id:
            model_config = TenantModelConfig.objects.filter(tenant=tenant, pk=model_config_id).first()

        template = AgentTemplate.objects.create(
            department=departamento,
            name=nome,
            role=cargo,
            objetivos=objetivos,
            employee=dono,
            persona_prompt=persona,
            tool_allowlist=tool_allowlist,
            rag_camadas=rag_camadas,
            skill_markdown_file=skill_markdown_file,
            blueprint=blueprint,
            model_config=model_config,
            created_by=employee,
            life_status="RASCUNHO",
            temperature=temperature,
            top_p=top_p,
            max_tokens=max_tokens,
            frequency_penalty=frequency_penalty,
            presence_penalty=presence_penalty,
        )

        # Se marcado como Gestor, definir como supervisor do departamento
        is_gestor = request.POST.get("is_gestor") == "true"
        if is_gestor and departamento:
            departamento.supervisor_agent = template
            departamento.save(update_fields=["supervisor_agent"])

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

        if is_gestor:
            messages.success(request, f"Agente '{nome}' criado como Gestor de Setor.")
        else:
            messages.success(request, f"Agente '{nome}' criado como rascunho.")
        return redirect("interface_no_code:equipe_organograma")

    return render(request, "interface_no_code/designer/wizard_novo_agente.html", {
        "departamentos": departamentos,
        "employees": employees,
        "ferramentas": ferramentas,
        "skills": skills,
        "rest_tools": rest_tools,
        "llm_configs": llm_configs,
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
    employee = getattr(request.user, "employee", None)
    if employee is None:
        return render(request, "interface_no_code/inbox.html", {"pendentes": []})

    tenant = employee.get_tenant()
    pedidos_execucao = ExecutionRequest.objects.filter(
        tenant=tenant,
        department=employee.department,
        status="pending_policy",
        approval_required=True,
    ).order_by("-created_at")

    pendentes = []
    for pedido in pedidos_execucao:
        pendentes.append(
            SimpleNamespace(
                id=pedido.id,
                action_description=f"{pedido.action} em {pedido.resource_scope.name}",
                proposed_payload=pedido.payload,
                status=pedido.status,
                risk_level=pedido.risk_level,
                created_at=pedido.created_at,
                action=pedido.action,
                resource_scope=pedido.resource_scope,
                payload=pedido.payload,
                source="execution_request",
            )
        )

    pendentes.extend(InboxDeAprovacao.pendentes_do_funcionario(employee.id))
    return render(request, "interface_no_code/inbox.html", {"pendentes": pendentes})


@login_required
@require_http_methods(["POST"])
def decidir_aprovacao(request, request_id, acao):
    """Executa Aprovar/Editar/Rejeitar no pedido."""
    execution_request = ExecutionRequest.objects.filter(pk=request_id).first()
    if execution_request is not None:
        feedback = request.POST.get("feedback", "")
        if acao == "aprovar":
            ExecutionBroker().approve_request(
                execution_request_id=str(execution_request.id),
                approver=request.user,
                approved=True,
                reason=feedback or "Aprovado pelo supervisor no inbox.",
            )
        elif acao == "rejeitar":
            ExecutionBroker().approve_request(
                execution_request_id=str(execution_request.id),
                approver=request.user,
                approved=False,
                reason=feedback or "Rejeitado pelo supervisor no inbox.",
            )
        elif acao == "editar":
            novo_payload = request.POST.get("novo_payload")
            if novo_payload:
                try:
                    payload = json.loads(novo_payload)
                except json.JSONDecodeError:
                    payload = {"novo_payload": novo_payload}
                execution_request.payload = payload
                execution_request.save(update_fields=["payload"])
            ExecutionBroker().approve_request(
                execution_request_id=str(execution_request.id),
                approver=request.user,
                approved=True,
                reason=(request.POST.get("feedback", "") or "Payload ajustado e aprovado pelo supervisor."),
            )
        return redirect("interface_no_code:inbox_aprovacao")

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


@login_required
def super_admin_portal(request):
    """Portal do Super Admin para gerenciar todos os tenants."""
    if not request.user.is_superuser:
        from django.http import HttpResponseForbidden
        return HttpResponseForbidden("Acesso restrito a super administradores.")

    from multi_tenant.models import Tenant, Department, Employee

    tenants = Tenant.objects.all().order_by("-created_at")
    total_tenants = tenants.count()
    total_departments = Department.objects.count()
    total_users = Employee.objects.count()

    tenants_com_stats = []
    for t in tenants:
        dept_count = Department.objects.filter(tenant=t).count()
        user_count = Employee.objects.filter(department__tenant=t).count()
        from agente_runtime.models import AgentTemplate, AgentSession
        agent_count = AgentTemplate.objects.filter(department__tenant=t).count()
        session_count = AgentSession.objects.filter(employee__department__tenant=t).count()
        tenants_com_stats.append({
            "tenant": t,
            "dept_count": dept_count,
            "user_count": user_count,
            "agent_count": agent_count,
            "session_count": session_count,
        })

    return render(
        request,
        "interface_no_code/super_admin/portal.html",
        {
            "tenants_com_stats": tenants_com_stats,
            "total_tenants": total_tenants,
            "total_departments": total_departments,
            "total_users": total_users,
        },
    )


@login_required
@require_http_methods(["GET"])
def painel_orquestracao(request):
    """Painel de orquestracao visual: workflows e status de execucao."""
    tenant = getattr(request, "tenant", None)
    if tenant is None:
        return render(request, "interface_no_code/erro_tenant.html", status=403)

    from agente_runtime.models import AgentWorkflow, WorkflowAgent, AgentSession

    workflows = AgentWorkflow.objects.filter(tenant=tenant).prefetch_related("agents__template")

    workflows_com_status = []
    for wf in workflows:
        agents = wf.agents.all().select_related("template")
        sessoes = AgentSession.objects.filter(
            agent_template__in=[a.template for a in agents]
        ).order_by("-created_at")[:5]
        workflows_com_status.append({
            "workflow": wf,
            "agents": agents,
            "sessoes_recentes": sessoes,
        })

    return render(
        request,
        "interface_no_code/designer/orquestracao.html",
        {
            "workflows_com_status": workflows_com_status,
        },
    )