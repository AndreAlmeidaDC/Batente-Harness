# TRACE: 008-alta-coesao-baixo-acoplamento | Wizard agente/equipe | sha256:a3b1e6c3
"""Views do Gêmeo Digital — Organograma e Wizard de Contratação de Equipe PME."""

import json
import logging

from django.contrib import messages
from django.contrib.auth.decorators import login_required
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
    """Ponto único de criação: redireciona para o Designer.

    O fluxo canônico de criação/contratação de colaborador digital é
    ``/designer/novo/`` (wizard completo com Kit Harness, persona, plugins,
    hiperparâmetros e política de IA). Esta view mantém apenas a ação
    ``importar_biblioteca`` (alocação de rascunho/pausado), usada pelo
    organograma; os demais acessos são redirecionados para o Designer.
    """
    tenant = tenant_do(request)
    if tenant is None:
        return render(request, "interface_no_code/erro_tenant.html", status=403)

    if request.method == "POST" and request.POST.get("acao") == "importar_biblioteca":
        agent_template_id = request.POST.get("agent_template_id")
        agente = get_object_or_404(
            AgentTemplate,
            pk=agent_template_id,
            department__tenant=tenant,
        )
        aplicar_kit_harness(agente)
        agente.ativar()
        messages.success(request, f"'{agente.name}' alocado na equipe com Kit Harness aplicado.")
        return redirect("interface_no_code:equipe_organograma")

    # GET ou POST legado de criação -> caminho canônico
    if request.method == "POST":
        messages.info(
            request,
            "A criação de colaboradores agora é feita pelo Designer (caminho único).",
        )
    return redirect("interface_no_code:criar_agente_wizard")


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
