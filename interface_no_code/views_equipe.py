# TRACE: 008-alta-coesao-baixo-acoplamento | Wizard agente/equipe | sha256:91bf94b2
"""Views do Gêmeo Digital — Organograma e Wizard de Contratação de Equipe PME."""

import json
import logging

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from agente_runtime.models import AgentSession, AgentTemplate
from interface_no_code.permissoes_ui import requerir_supervisor, tenant_do
from interface_no_code.services.equipe_kit import aplicar_kit_harness
from interface_no_code.services.organograma_service import gerar_arvore_equipe
from multi_tenant.models import Department
from rag.models import RagChunk, RagDocumento

logger = logging.getLogger(__name__)

# ─── Constantes do Kit Harness ──────────────────────────────────────────────
_KIT_HARNESS_TOOLS = ["verificacao_execucao", "llm_as_judge"]
_KIT_HARNESS_SPEC = {"auditoria_lgpd": True, "observabilidade_metrics": True}


# ─── Organograma (Gêmeo Digital) ────────────────────────────────────────────


@login_required
def equipe_organograma(request):
    """Tela principal do Gêmeo Digital: árvore top-down da empresa."""
    tenant = tenant_do(request)
    if tenant is None:
        return render(request, "interface_no_code/erro_tenant.html", status=403)

    arvore = gerar_arvore_equipe(str(tenant.id))

    # IDs de agentes com sessão RUNNING para highlight via HTMX
    agentes_ativos_ids = list(
        AgentSession.objects.filter(
            agent_template__department__tenant=tenant,
            status="RUNNING",
        )
        .values_list("agent_template_id", flat=True)
        .distinct()
    )
    # Serializa como JSON válido para o JavaScript
    agentes_ativos_json = json.dumps([str(a) for a in agentes_ativos_ids])

    # Agentes da biblioteca (inativos/rascunhos disponíveis p/ alocação)
    biblioteca = (
        AgentTemplate.objects.filter(
            department__tenant=tenant,
            life_status__in=["RASCUNHO", "PAUSADO", "DESATIVADO"],
        )
        .select_related("department")
        .order_by("name")
    )

    todos_agentes = (
        AgentTemplate.objects.filter(department__tenant=tenant)
        .select_related("department")
        .order_by("department__name", "name")
    )

    return render(
        request,
        "interface_no_code/equipe/organograma.html",
        {
            "arvore": arvore,
            "agentes_ativos_ids": [str(a) for a in agentes_ativos_ids],
            "agentes_ativos_json": agentes_ativos_json,
            "biblioteca": biblioteca,
            "departamentos": Department.objects.filter(tenant=tenant).order_by("name"),
            "agentes_empresa": todos_agentes,
        },
    )


@login_required
@require_http_methods(["GET"])
def equipe_status_execucao(request):
    """Endpoint HTMX que retorna JSON com IDs de agentes em execução."""
    import json as _json

    tenant = tenant_do(request)
    if tenant is None:
        from django.http import JsonResponse

        return JsonResponse([], safe=False)

    agentes_ativos_ids = list(
        AgentSession.objects.filter(
            agent_template__department__tenant=tenant,
            status="RUNNING",
        )
        .values_list("agent_template_id", flat=True)
        .distinct()
    )
    from django.http import JsonResponse

    return JsonResponse([str(a) for a in agentes_ativos_ids], safe=False)


# ─── Wizard de Contratação ───────────────────────────────────────────────────


@requerir_supervisor
def equipe_contratar(request):
    """Wizard PME de contratação ou alocação de Colaborador Digital.

    Dois modos:
      1. Criar do zero: dados básicos do cargo + ferramentas + memória.
      2. Importar biblioteca: ativa um agente rascunho/pausado existente.

    Em ambos os casos, o Kit Harness é aplicado obrigatoriamente.
    """
    tenant = tenant_do(request)
    if tenant is None:
        return render(request, "interface_no_code/erro_tenant.html", status=403)

    employee = request.user.employee
    departamentos = Department.objects.filter(tenant=tenant).order_by("name")

    # Contexto para o GET (exibe o wizard com bibliotecas e departamentos)
    from mcp_hub.models import McpServerConnector
    from ferramentas.models import RestToolConfig
    from skills.views import scoped_skills
    from billing_byok.models import TenantModelConfig

    ferramentas_mcp = McpServerConnector.objects.filter(tenant=tenant, is_active=True)
    ferramentas_rest = RestToolConfig.objects.filter(tenant=tenant, is_active=True)
    skills_disponiveis = scoped_skills(request).order_by("categoria", "nome")
    llm_configs = TenantModelConfig.objects.filter(tenant=tenant)
    biblioteca = (
        AgentTemplate.objects.filter(
            department__tenant=tenant,
            life_status__in=["RASCUNHO", "PAUSADO", "DESATIVADO"],
        )
        .select_related("department")
        .order_by("name")
    )

    if request.method == "POST":
        acao = request.POST.get("acao", "criar")

        # ── Modo 2: Importar da Biblioteca ──────────────────────────────
        if acao == "importar_biblioteca":
            agent_template_id = request.POST.get("agent_template_id")
            agente = get_object_or_404(
                AgentTemplate,
                pk=agent_template_id,
                department__tenant=tenant,
            )
            aplicar_kit_harness(agente)
            agente.ativar()
            messages.success(
                request, f"'{agente.name}' alocado na equipe com Kit Harness aplicado."
            )
            return redirect("interface_no_code:equipe_organograma")

        # ── Modo 1: Criar do Zero ────────────────────────────────────────
        nome = request.POST.get("nome", "").strip()
        if not nome:
            messages.error(request, "Informe o nome do Colaborador Digital.")
            return redirect("interface_no_code:equipe_contratar")

        cargo = request.POST.get("cargo", "").strip()
        objetivos = request.POST.get("objetivos", "").strip()
        department_id = request.POST.get("department_id", "")

        departamento = employee.department
        if department_id:
            departamento = (
                Department.objects.filter(tenant=tenant, pk=department_id).first() or departamento
            )

        model_config_id = request.POST.get("model_config_id", "")
        model_config = None
        if model_config_id:
            from billing_byok.models import TenantModelConfig

            model_config = TenantModelConfig.objects.filter(
                tenant=tenant, pk=model_config_id
            ).first()

        # Ferramentas de trabalho (abstraídas sobre MCP + REST)
        mcp_ids = request.POST.getlist("ferramentas_trabalho_mcp")
        rest_ids = request.POST.getlist("ferramentas_trabalho_rest")
        rag_camadas = request.POST.getlist("camadas_memoria")

        # Converter IDs de ferramentas REST em nomes para o tool_allowlist
        tool_allowlist = []
        if rest_ids:
            from ferramentas.models import RestToolConfig

            rest_configs = RestToolConfig.objects.filter(id__in=rest_ids, tenant=tenant)
            for config in rest_configs:
                # Formato: rest_{nome_normalizado} (conforme rest_bridge.py)
                nome_tool = f"rest_{config.nome.lower().replace(' ', '_').replace('-', '_')}"
                tool_allowlist.append(nome_tool)

        # Cria com valores padrão seguros (hiperparâmetros não expostos ao PME)
        agente = AgentTemplate.objects.create(
            department=departamento,
            name=nome,
            role=cargo,
            objetivos=objetivos,
            created_by=employee,
            life_status="ATIVO",
            model_config=model_config,
            rag_camadas=rag_camadas,
            tool_allowlist=tool_allowlist,
            # Valores padrão conservadores
            temperature=0.4,
            top_p=0.9,
            max_tokens=2048,
        )

        if mcp_ids:
            mcp_validos = ferramentas_mcp.filter(pk__in=mcp_ids).values_list("pk", flat=True)
            agente.mcp_servers.set(mcp_validos)

        # Skills (apenas do escopo do usuário)
        skill_ids = request.POST.getlist("skills")
        if skill_ids:
            from skills.models import AgentSkill

            skills_validas = skills_disponiveis.filter(pk__in=skill_ids).values_list(
                "pk", flat=True
            )
            for sid in skills_validas:
                AgentSkill.objects.create(agent_template=agente, skill_id=sid, ativa=True)

        # Kit Harness: SEMPRE aplicado — garante compliance e segurança
        aplicar_kit_harness(agente)

        messages.success(request, f"Colaborador '{nome}' contratado com Kit Harness aplicado.")
        return redirect("interface_no_code:equipe_organograma")

    return render(
        request,
        "interface_no_code/equipe/wizard_contratacao.html",
        {
            "departamentos": departamentos,
            "ferramentas_mcp": ferramentas_mcp,
            "ferramentas_rest": ferramentas_rest,
            "skills_disponiveis": skills_disponiveis,
            "llm_configs": llm_configs,
            "biblioteca": biblioteca,
        },
    )


# ─── Mover Agente entre Departamentos ───────────────────────────────────────


@requerir_supervisor
@require_http_methods(["POST"])
def mover_agente(request):
    """Move um agente para outro departamento e ajusta o RAG do departamento/agente."""
    tenant = tenant_do(request)
    if tenant is None:
        return render(request, "interface_no_code/erro_tenant.html", status=403)

    agente_id = request.POST.get("agente_id")
    department_id = request.POST.get("department_id")

    if not agente_id or not department_id:
        messages.error(request, "Dados inválidos para mover agente.")
        return redirect("interface_no_code:equipe_organograma")

    agente = get_object_or_404(
        AgentTemplate,
        pk=agente_id,
        department__tenant=tenant,
    )

    novo_departamento = get_object_or_404(
        Department,
        pk=department_id,
        tenant=tenant,
    )

    departamento_antigo = agente.department
    if departamento_antigo == novo_departamento:
        messages.info(
            request, f"'{agente.name}' já está no departamento '{novo_departamento.name}'."
        )
        return redirect("interface_no_code:equipe_organograma")

    # Mover documentos de conhecimento vinculados ao departamento antigo para o novo departamento.
    # Escopo ancorado no department/agent (ja tenant-derivados): documentos
    # do pipeline nascem com tenant=NULL e seriam perdidos aqui (T144).
    RagDocumento.objects.filter(
        department=departamento_antigo,
        escopo="departamento",
    ).update(department=novo_departamento)

    RagChunk.objects.filter(
        department=departamento_antigo,
        escopo="departamento",
    ).update(department=novo_departamento)

    # Remover contextos específicos do agente para evitar mistura de memória entre departamentos.
    RagDocumento.objects.filter(
        agent_template=agente,
        escopo="agente",
    ).delete()

    agente.department = novo_departamento
    agente.save(update_fields=["department"])

    messages.warning(
        request,
        "Acesso de conhecimento ajustado: documentos do departamento foram movidos para o novo setor e os documentos específicos do agente foram removidos para evitar mistura de contexto.",
    )
    messages.success(
        request,
        f"'{agente.name}' movido de '{departamento_antigo.name}' para '{novo_departamento.name}'.",
    )
    return redirect("interface_no_code:equipe_organograma")
