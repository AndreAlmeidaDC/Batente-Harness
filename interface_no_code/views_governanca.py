# TRACE: 008-alta-coesao-baixo-acoplamento | Governance levels UI | sha256:b4f522a1
"""Views de governança (Super Admin do tenant): painel, departamentos,
usuários e níveis de governança.
"""

from django.contrib import messages
from django.contrib.auth.models import User
from django.shortcuts import get_object_or_404, redirect, render

from agente_runtime.models import AgentSession, AgentTemplate
from interface_no_code.forms import DepartamentoForm, NivelGovernancaForm, UsuarioForm
from interface_no_code.permissoes_ui import (
    departamento_do,
    e_supervisor,
    e_tenant_admin,
    requerir_supervisor,
    requerir_tenant_admin,
    tenant_do,
)
from multi_tenant.models import Department, Employee, GovernanceLevel


@requerir_tenant_admin
def governanca(request):
    """Painel do Super Admin: resumo da governança da empresa."""
    tenant = tenant_do(request)
    context = {
        "tenant": tenant,
        "departamentos": Department.objects.filter(tenant=tenant).count(),
        "usuarios": Employee.objects.filter(department__tenant=tenant).count(),
        "niveis": GovernanceLevel.objects.filter(tenant=tenant).count(),
        "agentes": AgentTemplate.objects.filter(department__tenant=tenant).count(),
        "sessoes": AgentSession.objects.filter(employee__department__tenant=tenant).count(),
    }
    return render(request, "interface_no_code/governanca/painel.html", context)


@requerir_tenant_admin
def departamentos(request):
    """Lista de departamentos do tenant."""
    tenant = tenant_do(request)
    deps = (
        Department.objects.filter(tenant=tenant)
        .prefetch_related("employees", "agent_templates")
        .select_related("supervisor_agent")
    )
    return render(
        request,
        "interface_no_code/governanca/departamentos.html",
        {"departamentos": deps, "tenant": tenant},
    )


@requerir_tenant_admin
def presets(request):
    """Lista de presets de departamento para criação rápida (T040)."""
    from interface_no_code.presets import PRESETS

    tenant = tenant_do(request)
    existentes = set(Department.objects.filter(tenant=tenant).values_list("name", flat=True))
    itens = []
    for slug, preset in PRESETS.items():
        itens.append({"slug": slug, **preset, "ja_criado": preset["nome"] in existentes})
    return render(
        request,
        "interface_no_code/governanca/presets.html",
        {"presets": itens, "tenant": tenant},
    )


@requerir_tenant_admin
def ativar_preset(request, slug):
    """Ativa um preset: cria o departamento e seus agentes iniciais (T040)."""
    from interface_no_code.presets import obter_preset

    tenant = tenant_do(request)
    preset = obter_preset(slug)
    if preset is None:
        messages.error(request, "Preset não encontrado.")
        return redirect("interface_no_code:presets")

    if Department.objects.filter(tenant=tenant, name=preset["nome"]).exists():
        messages.warning(request, f"O departamento '{preset['nome']}' já existe.")
        return redirect("interface_no_code:presets")

    departamento = Department.objects.create(
        tenant=tenant, name=preset["nome"], description=preset["descricao"]
    )
    criados = 0
    for agente in preset["agentes"]:
        AgentTemplate.objects.create(
            department=departamento,
            name=agente["nome"],
            role=agente["cargo"],
            persona_prompt=agente["persona"],
            tool_allowlist=agente["ferramentas"],
            life_status="RASCUNHO",
        )
        criados += 1

    messages.success(
        request,
        f"Preset '{preset['nome']}' ativado: departamento criado com {criados} agentes iniciais.",
    )
    return redirect("interface_no_code:departamentos")


@requerir_tenant_admin
def departamento_form(request, departamento_id=None):
    """Cria ou edita um departamento."""
    tenant = tenant_do(request)
    departamento = None
    if departamento_id:
        departamento = get_object_or_404(Department, pk=departamento_id, tenant=tenant)

    form = DepartamentoForm(request.POST or None, instance=departamento, tenant=tenant)
    if request.method == "POST" and form.is_valid():
        form.save()
        acao = "atualizado" if departamento else "criado"
        messages.success(request, f"Departamento {acao} com sucesso.")
        return redirect("interface_no_code:departamentos")

    return render(
        request,
        "interface_no_code/governanca/departamento_form.html",
        {"form": form, "departamento": departamento},
    )


@requerir_tenant_admin
def usuarios(request):
    """Lista de usuários do tenant com papel e status."""
    tenant = tenant_do(request)
    funcionarios = Employee.objects.filter(department__tenant=tenant).select_related(
        "user", "department"
    )
    return render(
        request,
        "interface_no_code/governanca/usuarios.html",
        {"funcionarios": funcionarios, "tenant": tenant},
    )


@requerir_tenant_admin
def usuario_form(request, user_id=None):
    """Cria ou edita um usuário/employee com papel e departamento."""
    tenant = tenant_do(request)
    usuario = None
    if user_id:
        usuario = get_object_or_404(
            Employee.objects.select_related("user"), pk=user_id, department__tenant=tenant
        )

    if request.method == "POST":
        form = UsuarioForm(request.POST, tenant=tenant)
        if form.is_valid():
            form.executar()
            messages.success(request, "Usuário criado com sucesso.")
            return redirect("interface_no_code:usuarios")
        return render(request, "interface_no_code/governanca/usuario_form.html", {"form": form})

    if usuario:
        form = UsuarioForm(
            tenant=tenant,
            initial={
                "username": usuario.user.username,
                "nome_completo": usuario.user.get_full_name() or usuario.user.username,
                "email": usuario.user.email,
                "departamento": usuario.department_id,
                "governance_level": usuario.governance_level_id,
                "papel": (
                    "admin"
                    if usuario.is_tenant_admin
                    else "supervisor"
                    if usuario.is_department_admin
                    else "funcionario"
                ),
            },
        )
    else:
        form = UsuarioForm(tenant=tenant)
    return render(
        request,
        "interface_no_code/governanca/usuario_form.html",
        {"form": form, "usuario": usuario},
    )


@requerir_tenant_admin
def usuario_status(request, user_id):
    """Ativa ou desativa um usuário."""
    tenant = tenant_do(request)
    usuario = get_object_or_404(
        Employee.objects.select_related("user"), pk=user_id, department__tenant=tenant
    )
    usuario.user.is_active = not usuario.user.is_active
    usuario.user.save(update_fields=["is_active"])
    estado = "ativado" if usuario.user.is_active else "desativado"
    messages.success(request, f"Usuário '{usuario.user.username}' {estado}.")
    return redirect("interface_no_code:usuarios")


@requerir_tenant_admin
def niveis(request):
    """Lista de níveis de governança do tenant."""
    tenant = tenant_do(request)
    niveis_lista = GovernanceLevel.objects.filter(tenant=tenant)
    return render(
        request,
        "interface_no_code/governanca/niveis.html",
        {"niveis": niveis_lista, "tenant": tenant},
    )


@requerir_tenant_admin
def nivel_form(request, nivel_id=None):
    """Cria ou edita um nível de governança."""
    tenant = tenant_do(request)
    nivel = None
    if nivel_id:
        nivel = get_object_or_404(GovernanceLevel, pk=nivel_id, tenant=tenant)

    form = NivelGovernancaForm(request.POST or None, instance=nivel, tenant=tenant)
    if request.method == "POST" and form.is_valid():
        form.save()
        acao = "atualizado" if nivel else "criado"
        messages.success(request, f"Nível de governança {acao} com sucesso.")
        return redirect("interface_no_code:niveis")

    return render(
        request,
        "interface_no_code/governanca/nivel_form.html",
        {"form": form, "nivel": nivel},
    )
