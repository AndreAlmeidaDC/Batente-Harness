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
from billing_byok.models import TenantByokConfig, TenantModelConfig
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
        return JsonResponse(
            {
                "texto_melhorado": resultado["content"],
                "tokens": resultado.get("usage", {}),
            }
        )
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

    return JsonResponse(
        {
            "id": str(doc.id),
            "document_name": doc.document_name,
            "status": doc.status,
        }
    )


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
    from billing_byok.models import TenantModelConfig

    hoje = timezone.now().date()
    dias_semana_nomes = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]

    # Cores por provedor
    CORES_PROVEDOR = {
        "openai": "#10b981",
        "anthropic": "#6366f1",
        "google": "#f59e0b",
        "mistral": "#ec4899",
        "deepseek": "#06b6d4",
        "outro": "#94a3b8",
    }

    # Buscar modelos configurados do tenant para legendas dinâmicas
    modelos_config = TenantModelConfig.objects.filter(tenant=tenant, is_active=True)
    provedores_ativos = set()
    for mc in modelos_config:
        provedores_ativos.add(mc.provider.lower())

    # Se não houver modelos configurados, buscar dos dados
    if not provedores_ativos:
        ultimos_provedores = (
            CustoRecurso.objects.filter(tenant=tenant, recurso="llm")
            .values_list("provedor", flat=True)
            .distinct()[:10]
        )
        for p in ultimos_provedores:
            if p:
                provedores_ativos.add(p.split("/")[0].lower() if "/" in p else p.lower())

    # Coletar dados dos últimos 7 dias
    dias_dados = []
    max_tokens_dia = 1

    for i in range(6, -1, -1):
        dia_dt = hoje - timedelta(days=i)
        nome_dia = dias_semana_nomes[dia_dt.weekday()]

        custos_dia = CustoRecurso.objects.filter(
            tenant=tenant, recurso="llm", created_at__date=dia_dt
        )

        # Agrupar por provedor
        por_provedor = {}
        for p in provedores_ativos:
            tokens = (
                custos_dia.filter(provedor__icontains=p).aggregate(s=Sum("quantidade"))["s"] or 0
            )
            if tokens > 0:
                por_provedor[p] = float(tokens)

        # "outros" = tudo que não se encaixa nos provedores conhecidos
        filtro_outros = custos_dia
        for p in provedores_ativos:
            filtro_outros = filtro_outros.exclude(provedor__icontains=p)
        tokens_outros = filtro_outros.aggregate(s=Sum("quantidade"))["s"] or 0
        if tokens_outros > 0:
            por_provedor["outro"] = float(tokens_outros)

        total_dia = sum(por_provedor.values())
        if total_dia > max_tokens_dia:
            max_tokens_dia = total_dia

        dias_dados.append(
            {
                "dia": nome_dia,
                "data": dia_dt.strftime("%d/%m"),
                "por_provedor": por_provedor,
                "total": total_dia,
            }
        )

    # Calcular porcentagens relativas de altura para as barras do gráfico
    for item in dias_dados:
        if max_tokens_dia > 0 and item["total"] > 0:
            altura_total_pct = min(80.0, (item["total"] / max_tokens_dia) * 80.0)
            item["barras"] = []
            for provedor, tokens in item["por_provedor"].items():
                pct = round(altura_total_pct * (tokens / item["total"]), 1)
                cor = CORES_PROVEDOR.get(provedor, CORES_PROVEDOR["outro"])
                nome = provedor.capitalize()
                item["barras"].append(
                    {"provedor": provedor, "nome": nome, "cor": cor, "pct": pct, "tokens": tokens}
                )
        else:
            item["barras"] = []

    # Legenda dinâmica para o template
    modelos_legenda = []
    for p in sorted(provedores_ativos):
        modelos_legenda.append(
            {
                "nome": p.capitalize(),
                "cor": CORES_PROVEDOR.get(p, CORES_PROVEDOR["outro"]),
            }
        )

    # Atividades recentes reais: ultimos passos de sessões e pedidos de aprovação
    atividades_recentes = []

    # Passos de sessão executados recentes
    passos = (
        SessionStep.objects.filter(session__employee__department__tenant=tenant)
        .select_related("session__agent_template", "session__employee")
        .order_by("-created_at")[:10]
    )
    for p in passos:
        atividades_recentes.append(
            {
                "tipo": "step",
                "agente": p.session.agent_template.name,
                "descricao": f"executou ação '{p.action}'" + (f" ({p.tool})" if p.tool else ""),
                "criado_em": p.created_at,
                "status": p.status,
            }
        )

    # Pedidos de aprovação recentes
    aprovacoes = (
        ApprovalRequest.objects.filter(employee__department__tenant=tenant)
        .select_related("session__agent_template")
        .order_by("-decided_at", "-id")[:10]
    )
    for a in aprovacoes:
        desc_status = (
            "aguarda aprovação"
            if a.status == "PENDING"
            else f"pedido {a.get_status_display().lower()}"
        )
        atividades_recentes.append(
            {
                "tipo": "approval",
                "agente": a.session.agent_template.name,
                "descricao": f"{a.action_description} ({desc_status}).",
                "criado_em": a.decided_at or a.session.created_at,
                "status": a.status,
                "is_pending": a.status == "PENDING",
            }
        )

    # Ordenar atividades por data de criação decrescente e pegar as 10 mais recentes
    atividades_recentes.sort(key=lambda x: x["criado_em"], reverse=True)
    atividades_recentes = atividades_recentes[:10]

    pendentes_execucao = ExecutionRequest.objects.filter(
        tenant=tenant,
        department=request.user.employee.department,
        status="pending_policy",
        approval_required=True,
    ).count()

    # Métricas macro de negócio
    mes_atual = timezone.now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    custo_mes = (
        CustoRecurso.objects.filter(tenant=tenant, created_at__gte=mes_atual).aggregate(
            total=Sum("custo")
        )["total"]
        or 0
    )
    total_tokens = (
        CustoRecurso.objects.filter(tenant=tenant).aggregate(total=Sum("quantidade"))["total"] or 0
    )
    sessoes_mes = AgentSession.objects.filter(
        employee__department__tenant=tenant, created_at__gte=mes_atual
    ).count()

    # Taxa de aprovação (sessões completadas / total)
    sessoes_total = AgentSession.objects.filter(employee__department__tenant=tenant).count()
    sessoes_completadas = AgentSession.objects.filter(
        employee__department__tenant=tenant, status="COMPLETED"
    ).count()
    taxa_aprovacao = (sessoes_completadas / sessoes_total * 100) if sessoes_total > 0 else 0

    # Total de agentes ativos
    agentes_ativos = AgentTemplate.objects.filter(
        department__tenant=tenant, life_status__in=["PRONTO", "ATIVO"]
    ).count()

    context = {
        "tenant": tenant,
        "agentes": AgentTemplate.objects.filter(department__tenant=tenant).count(),
        "agentes_ativos": agentes_ativos,
        "sessoes": AgentSession.objects.filter(
            employee__department__tenant=tenant, employee=request.user.employee
        ).count(),
        "sessoes_mes": sessoes_mes,
        "pendentes": (
            ApprovalRequest.objects.filter(employee=request.user.employee, status="PENDING").count()
            + pendentes_execucao
        ),
        "custo_mes": float(custo_mes),
        "total_tokens": total_tokens,
        "taxa_aprovacao": taxa_aprovacao,
        "dias_dados": dias_dados,
        "max_tokens_label": f"{int(max_tokens_dia):,}" if max_tokens_dia > 1 else "100",
        "meio_tokens_label": f"{int(max_tokens_dia / 2):,}" if max_tokens_dia > 1 else "50",
        "modelos_legenda": modelos_legenda,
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

    return render(
        request,
        "interface_no_code/painel_executivo.html",
        {
            "departamentos": list(departamentos),
            "recursos": list(recursos),
        },
    )


@login_required
@require_http_methods(["GET", "POST"])
def chat_agente(request, session_id=None):
    """Pagina de chat do funcionario com o agente (envia mensagem ao runtime)."""
    from django.db import transaction
    from agente_runtime.tasks import executar_sessao

    tenant = getattr(request, "tenant", None)
    if tenant is None:
        return render(request, "interface_no_code/erro_tenant.html", status=403)

    if request.method == "POST" and session_id:
        mensagem = request.POST.get("mensagem", "").strip()
        anexos = request.FILES.getlist("anexos")

        # Processar anexos via markitdown
        partes = []
        if mensagem:
            partes.append(mensagem)
        for anexo in anexos:
            try:
                import tempfile
                from pathlib import Path
                from rag.leitura import ler_arquivo

                with tempfile.NamedTemporaryFile(
                    delete=False, suffix=Path(anexo.name).suffix
                ) as tmp:
                    for chunk in anexo.chunks():
                        tmp.write(chunk)
                    tmp_path = tmp.name
                conteudo = ler_arquivo(tmp_path)
                partes.append(f"[Arquivo: {anexo.name}]\n{conteudo[:8000]}")
                Path(tmp_path).unlink(missing_ok=True)
            except Exception:
                partes.append(f"[Arquivo: {anexo.name}] (falha ao ler)")

        mensagem_composta = "\n\n".join(partes) if partes else ""
        if mensagem_composta:
            sid = str(session_id)
            transaction.on_commit(lambda: executar_sessao.delay(sid, mensagem_composta))
        return redirect("interface_no_code:chat_agente_sessao", session_id=session_id)

    from interface_no_code.permissoes_ui import scoped_templates

    agentes = (
        scoped_templates(request)
        .filter(
            life_status__in=["PRONTO", "ATIVO"],
        )
        .order_by("name")
    )
    sessions = AgentSession.objects.filter(
        employee__department__tenant=tenant, employee=request.user.employee
    ).order_by("-created_at")
    active = sessions.filter(pk=session_id).first() if session_id else None
    config = TenantByokConfig.objects.filter(tenant=tenant).first()
    tem_modelo = TenantModelConfig.objects.filter(tenant=tenant, is_active=True).exists()
    return render(
        request,
        "interface_no_code/chat_agente.html",
        {
            "sessions": sessions,
            "active_session": active,
            "agentes": agentes,
            "historico": [
                m
                for m in (active.state_data or {}).get("messages", [])
                if m.get("role") in ("user", "assistant")
            ]
            if active
            else [],
            "live_status": (active.state_data or {}).get("live_status", {}) if active else {},
            "ia_nao_conectada": not tem_modelo
            and (
                config is None
                or not (config.byok_api_key_vault_ref or config.platform_api_key_vault_ref)
            ),
        },
    )


@login_required
@require_http_methods(["POST"])
def nova_sessao(request):
    """Inicia uma sessão com um agente e a primeira mensagem do usuário."""
    from django.db import transaction
    from agente_runtime.models import AgentSession
    from agente_runtime.tasks import executar_sessao

    from interface_no_code.permissoes_ui import scoped_templates

    template_id = request.POST.get("agente_id")
    mensagem = request.POST.get("mensagem", "").strip()
    assunto = request.POST.get("assunto", "").strip()
    template = get_object_or_404(
        scoped_templates(request),
        pk=template_id,
    )
    sessao = AgentSession.objects.create(
        agent_template=template,
        employee=request.user.employee,
        subject=assunto,
        max_turns=template.spec_json.get("limites", {}).get("max_turns", 15)
        if template.spec_json
        else 15,
    )
    if mensagem:
        session_id = str(sessao.id)
        transaction.on_commit(lambda: executar_sessao.delay(session_id, mensagem))
    return redirect("interface_no_code:chat_agente_sessao", session_id=sessao.id)


@login_required
@require_http_methods(["POST"])
def retry_sessao(request, session_id):
    """Retenta a ultima mensagem de uma sessao que falhou."""
    from django.db import transaction
    from agente_runtime.tasks import executar_sessao

    sessao = get_object_or_404(
        AgentSession,
        pk=session_id,
        employee=request.user.employee,
    )
    if sessao.status != "FAILED":
        return redirect("interface_no_code:chat_agente_sessao", session_id=session_id)

    # Recuperar a ultima mensagem do usuario
    messages = (sessao.state_data or {}).get("messages", [])
    ultima_msg_usuario = ""
    for msg in reversed(messages):
        if msg.get("role") == "user":
            ultima_msg_usuario = msg.get("content", "")
            break

    if not ultima_msg_usuario:
        return redirect("interface_no_code:chat_agente_sessao", session_id=session_id)

    # Resetar status para RUNNING e re-executar
    sessao.status = "RUNNING"
    sessao.finished_at = None
    sessao.save(update_fields=["status", "finished_at"])

    sid = str(sessao.id)
    transaction.on_commit(lambda: executar_sessao.delay(sid, ultima_msg_usuario))
    return redirect("interface_no_code:chat_agente_sessao", session_id=session_id)


@login_required
@require_http_methods(["POST"])
def encerrar_sessao(request, session_id):
    """Encerra manualmente uma sessao de chat."""
    sessao = get_object_or_404(
        AgentSession,
        pk=session_id,
        employee=request.user.employee,
    )
    if sessao.status in ("RUNNING", "WAITING_FOR_APPROVAL"):
        sessao.status = "COMPLETED"
        sessao.save()
    return redirect("interface_no_code:chat_agente")


@login_required
@require_http_methods(["GET"])
def chat_status_ajax(request, session_id):
    """Endpoint AJAX que retorna live_status da sessao em JSON.

    Usado pelo polling do frontend para atualizar a sanfona de
    raciocinio em tempo real sem recarregar a pagina inteira.

    Returns:
        JsonResponse com live_status, status e current_turn.
    """
    sessao = get_object_or_404(
        AgentSession,
        pk=session_id,
        employee=request.user.employee,
    )
    state_data = sessao.state_data or {}
    return JsonResponse(
        {
            "status": sessao.status,
            "current_turn": sessao.current_turn,
            "live_status": state_data.get("live_status", {"phase": "idle", "steps": []}),
        }
    )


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
                reason=(
                    request.POST.get("feedback", "")
                    or "Payload ajustado e aprovado pelo supervisor."
                ),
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
    """Relatorio final da sessao (rastreio, passos, custo, decisoes)."""
    sessao = get_object_or_404(AgentSession, pk=session_id)
    # Permitir acesso se e do proprio usuario OU se e sessao de sistema (agendamento)
    if sessao.employee is not None and sessao.employee != request.user.employee:
        from django.http import HttpResponseForbidden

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


@login_required
def super_admin_portal(request):
    """Portal do Super Admin para gerenciar todos os tenants."""
    if not request.user.is_superuser:
        from django.http import HttpResponseForbidden

        return HttpResponseForbidden("Acesso restrito a super administradores.")

    from multi_tenant.models import Tenant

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
        tenants_com_stats.append(
            {
                "tenant": t,
                "dept_count": dept_count,
                "user_count": user_count,
                "agent_count": agent_count,
                "session_count": session_count,
            }
        )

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
        workflows_com_status.append(
            {
                "workflow": wf,
                "agents": agents,
                "sessoes_recentes": sessoes,
            }
        )

    return render(
        request,
        "interface_no_code/designer/orquestracao.html",
        {
            "workflows_com_status": workflows_com_status,
        },
    )
