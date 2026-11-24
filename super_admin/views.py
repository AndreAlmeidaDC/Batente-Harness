# TRACE: 008-alta-coesao-baixo-acoplamento | Views do app super_admin. | sha256:af5ed2ec
"""Views do app super_admin.

Gerenciamento de tenants e usuarios master (super users).
Acesso restrito a super administradores (is_superuser=True).
"""

import logging

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib.auth.hashers import make_password
from django.db import transaction
from django.db.models import ProtectedError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from multi_tenant.models import Department, Employee, Tenant
from multi_tenant.onboarding import provisionar_tenant

User = get_user_model()
logger = logging.getLogger(__name__)


def _requer_super_admin(request):
    """Verifica se o usuario e super admin."""
    if not request.user.is_superuser:
        from django.http import HttpResponseForbidden

        return HttpResponseForbidden("Acesso restrito a super administradores.")
    return None


@require_http_methods(["GET", "POST"])
def primeiro_acesso(request):
    """Setup inicial via front-end: cria o primeiro super user + primeiro tenant.

    Rota publica (sem login). So esta disponivel quando NENHUM super user
    existe ainda no sistema (ovo e a galinha): apos o primeiro super user
    ser criado, a rota redireciona para o login.

    Avisa explicitamente que nao ha reset de senha para este primeiro super
    user: a senha definida aqui e a unica forma de acesso ao /super-admin/.
    """
    from django.contrib.auth import get_user_model

    User = get_user_model()

    # Se ja existe um super user, o setup ja foi feito: redireciona para login.
    if User.objects.filter(is_superuser=True).exists():
        return redirect("login")

    if request.method == "POST":
        username = (request.POST.get("username") or "").strip()
        email = (request.POST.get("email") or "").strip()
        nome_completo = (request.POST.get("nome_completo") or "").strip() or username
        password = request.POST.get("password") or ""
        password2 = request.POST.get("password2") or ""
        nome_empresa = (request.POST.get("nome_empresa") or "Empresa Demo").strip()
        nome_departamento = (request.POST.get("nome_departamento") or "Geral").strip()
        termo = request.POST.get("termo_nao_reset")

        erros = []
        if not username or not email or not password:
            erros.append("Usuario, e-mail e senha sao obrigatorios.")
        if password != password2:
            erros.append("As senhas nao conferem.")
        if len(password) < 8:
            erros.append("A senha deve ter pelo menos 8 caracteres.")
        if User.objects.filter(username=username).exists():
            erros.append("Este usuario ja existe.")
        if not termo:
            erros.append(
                "Voide confirmar que entende: nao ha reset de senha para este primeiro super user."
            )

        if erros:
            return render(
                request,
                "super_admin/primeiro_acesso_simples.html",
                {
                    "erros": erros,
                    "dados": request.POST,
                },
            )

        try:
            with transaction.atomic():
                user = User.objects.create_user(
                    username=username,
                    email=email,
                    password=password,
                    first_name=nome_completo,
                    is_staff=True,
                    is_superuser=True,
                )
                # Provisiona o tenant completo (departamento, employee, governance, billing).
                provisionar_tenant(
                    nome=nome_empresa,
                    admin_usuario=user,
                    nome_departamento=nome_departamento,
                )
        except Exception as exc:  # noqa: BLE001
            logger.exception("Falha ao criar primeiro super user")
            return render(
                request,
                "super_admin/primeiro_acesso_simples.html",
                {
                    "erros": [f"Erro ao criar o primeiro acesso: {exc}"],
                    "dados": request.POST,
                },
            )

        messages.success(
            request,
            "Primeiro acesso criado com sucesso. Guarde a senha: nao ha reset de senha para "
            "este primeiro super user. Faça login para acessar o portal.",
        )
        return redirect("login")

    return render(
        request,
        "super_admin/primeiro_acesso_simples.html",
    )


@login_required
@require_http_methods(["GET"])
def portal(request):
    """Portal principal do Super Admin com visao geral de tenants."""
    erro = _requer_super_admin(request)
    if erro:
        return erro

    tenants = Tenant.objects.all().order_by("-created_at")
    total_tenants = tenants.count()
    total_departments = Department.objects.count()
    total_users = Employee.objects.count()
    total_super_users = User.objects.filter(is_superuser=True).count()

    tenants_com_stats = []
    for t in tenants:
        dept_count = Department.objects.filter(tenant=t).count()
        user_count = Employee.objects.filter(department__tenant=t).count()
        from agente_runtime.models import AgentSession, AgentTemplate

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
        "super_admin/portal.html",
        {
            "tenants_com_stats": tenants_com_stats,
            "total_tenants": total_tenants,
            "total_departments": total_departments,
            "total_users": total_users,
            "total_super_users": total_super_users,
        },
    )


@login_required
@require_http_methods(["GET", "POST"])
def tenant_form(request, tenant_id=None):
    """Formulario para criar ou editar um tenant."""
    erro = _requer_super_admin(request)
    if erro:
        return erro

    if tenant_id:
        tenant = get_object_or_404(Tenant, pk=tenant_id)
        titulo = f"Editar Tenant: {tenant.name}"
    else:
        tenant = None
        titulo = "Criar Novo Tenant"

    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        if not name:
            messages.error(request, "Nome do tenant e obrigatorio.")
            return render(
                request,
                "super_admin/tenant_form.html",
                {"tenant": tenant, "titulo": titulo},
            )

        if tenant:
            tenant.name = name
            tenant.active_plan_status = request.POST.get(
                "active_plan_status", tenant.active_plan_status
            )
            tenant.save()
            messages.success(request, f"Tenant '{name}' atualizado com sucesso.")
            return redirect("super_admin:portal")

        username = request.POST.get("username", "").strip()
        email = request.POST.get("email", "").strip()
        password = request.POST.get("password", "")
        password2 = request.POST.get("password2", "")
        nome_completo = request.POST.get("nome_completo", "").strip()
        cnpj = request.POST.get("cnpj", "").strip() or None

        if not username or not email or not password:
            messages.error(
                request,
                "Para criar o tenant, informe usuário, e-mail e senha do administrador principal.",
            )
            return render(
                request,
                "super_admin/tenant_form.html",
                {"tenant": tenant, "titulo": titulo, "dados": request.POST},
            )

        if password != password2:
            messages.error(request, "As senhas do administrador principal nao conferem.")
            return render(
                request,
                "super_admin/tenant_form.html",
                {"tenant": tenant, "titulo": titulo, "dados": request.POST},
            )

        if len(password) < 8:
            messages.error(
                request, "A senha do administrador principal deve ter pelo menos 8 caracteres."
            )
            return render(
                request,
                "super_admin/tenant_form.html",
                {"tenant": tenant, "titulo": titulo, "dados": request.POST},
            )

        if User.objects.filter(username=username).exists():
            messages.error(request, "Nome de usuario do administrador principal ja existe.")
            return render(
                request,
                "super_admin/tenant_form.html",
                {"tenant": tenant, "titulo": titulo, "dados": request.POST},
            )

        admin_user = User.objects.create_user(
            username=username,
            email=email,
            password=password,
            first_name=nome_completo or username,
        )

        resultado = provisionar_tenant(
            nome=name,
            admin_usuario=admin_user,
            nome_departamento="Geral",
            cnpj=cnpj,
        )

        messages.success(
            request,
            f"Tenant '{name}' criado com sucesso. O usuário '{username}' foi habilitado como "
            f"administrador principal do departamento {resultado.departamento}.",
        )
        return redirect("super_admin:portal")

    return render(
        request,
        "super_admin/tenant_form.html",
        {"tenant": tenant, "titulo": titulo},
    )


@login_required
@require_http_methods(["GET"])
def tenant_detalhe(request, tenant_id):
    """Detalhe de um tenant com departamentos e usuarios."""
    erro = _requer_super_admin(request)
    if erro:
        return erro

    tenant = get_object_or_404(Tenant, pk=tenant_id)
    departamentos = Department.objects.filter(tenant=tenant).order_by("name")
    usuarios = (
        Employee.objects.filter(department__tenant=tenant)
        .select_related("user", "department")
        .order_by("user__username")
    )

    from agente_runtime.models import AgentTemplate

    agentes = AgentTemplate.objects.filter(department__tenant=tenant).order_by("name")

    return render(
        request,
        "super_admin/tenant_detalhe.html",
        {
            "tenant": tenant,
            "departamentos": departamentos,
            "usuarios": usuarios,
            "agentes": agentes,
        },
    )


@login_required
@require_http_methods(["GET", "POST"])
def tenant_resetar_senha(request, tenant_id):
    """Redefine a senha do usuario administrador do tenant."""
    erro = _requer_super_admin(request)
    if erro:
        return erro

    tenant = get_object_or_404(Tenant, pk=tenant_id)
    admin_employee = (
        Employee.objects.filter(
            department__tenant=tenant,
            is_tenant_admin=True,
        )
        .select_related("user", "department")
        .order_by("user__username")
        .first()
    )

    if admin_employee is None:
        messages.error(request, "Nenhum administrador principal foi encontrado para este tenant.")
        return redirect("super_admin:tenant_detalhe", tenant_id=tenant.id)

    if request.method == "POST":
        password = request.POST.get("password", "")
        password2 = request.POST.get("password2", "")

        if not password:
            messages.error(request, "A senha e obrigatoria.")
            return render(
                request,
                "super_admin/tenant_resetar_senha.html",
                {"tenant": tenant, "target_user": admin_employee.user},
            )

        if password != password2:
            messages.error(request, "As senhas nao conferem.")
            return render(
                request,
                "super_admin/tenant_resetar_senha.html",
                {"tenant": tenant, "target_user": admin_employee.user},
            )

        if len(password) < 8:
            messages.error(request, "A senha deve ter pelo menos 8 caracteres.")
            return render(
                request,
                "super_admin/tenant_resetar_senha.html",
                {"tenant": tenant, "target_user": admin_employee.user},
            )

        admin_employee.user.set_password(password)
        admin_employee.user.save(update_fields=["password"])
        messages.success(
            request,
            f"Senha do administrador '{admin_employee.user.username}' do tenant '{tenant.name}' redefinida com sucesso.",
        )
        return redirect("super_admin:tenant_detalhe", tenant_id=tenant.id)

    return render(
        request,
        "super_admin/tenant_resetar_senha.html",
        {"tenant": tenant, "target_user": admin_employee.user},
    )


def _objetos_bloqueando_exclusao(tenant):
    """Retorna lista de objetos relacionados que impedem a exclusao do tenant.

    Relacionamentos com on_delete=PROTECT bloqueiam a exclusao em cascata do
    Django. Se houver algum, o tenant nao pode ser excluido enquanto eles
    existirem.
    """
    bloqueados = []

    # multi_tenant: FKs com on_delete=PROTECT direto no tenant
    for dept in tenant.departments.all():
        bloqueados.append(f"Departamento '{dept.name}'")
    for maquina in tenant.machine_instances.all():
        bloqueados.append(f"Instancia local '{maquina.name or maquina.instance_key}'")

    # Outros apps com on_delete=PROTECT no tenant
    try:
        from billing_byok.models import TenantModelConfig

        for cfg in TenantModelConfig.objects.filter(tenant=tenant):
            bloqueados.append(f"Configuracao de modelo LLM '{cfg}'")
    except Exception:  # noqa: BLE001
        pass

    try:
        from agente_runtime.models import CustoRecurso

        for custo in CustoRecurso.objects.filter(tenant=tenant):
            bloqueados.append(f"Custo de recurso '{custo}'")
    except Exception:  # noqa: BLE001
        pass

    try:
        from mcp_hub.models import McpServerConnector

        for conn in McpServerConnector.objects.filter(tenant=tenant):
            bloqueados.append(f"Conector MCP '{conn}'")
    except Exception:  # noqa: BLE001
        pass

    try:
        from rag.models import RagDocumento

        for doc in RagDocumento.objects.filter(tenant=tenant):
            bloqueados.append(f"Documento RAG '{doc}'")
    except Exception:  # noqa: BLE001
        pass

    try:
        from plugin.models import PluginActivation

        for ativo in PluginActivation.objects.filter(tenant=tenant):
            bloqueados.append(f"Plugin ativado '{ativo}'")
    except Exception:  # noqa: BLE001
        pass

    return bloqueados


@login_required
@require_http_methods(["GET", "POST"])
def tenant_excluir(request, tenant_id):
    """Exclusao de tenant com confirmacao, validacao de senha e checagem de
    objetos relacionados que impedem a exclusao (FKs PROTECT).

    Retorna mensagem amigável em vez de erro 500 quando o tenant nao pode ser
    excluido porque ainda possui departamentos, configuracoes, documentos RAG,
    conectores MCP, plugins ativados ou outros objetos relacionados.
    """
    erro = _requer_super_admin(request)
    if erro:
        return erro

    tenant = get_object_or_404(Tenant, pk=tenant_id)

    if request.method == "POST":
        password = request.POST.get("password", "")
        if not request.user.check_password(password):
            messages.error(request, "Senha invalida. A exclusao nao foi concluida.")
            return render(request, "super_admin/tenant_excluir.html", {"tenant": tenant})

        # Checagem antecipada: lista objetos que bloqueiam a exclusao.
        bloqueados = _objetos_bloqueando_exclusao(tenant)
        if bloqueados:
            lista = "; ".join(bloqueados)
            messages.error(
                request,
                f"Nao foi possivel excluir o tenant '{tenant.name}' porque "
                f"ele ainda possui objetos relacionados: {lista}. "
                f"Remova esses objetos antes de tentar excluir o tenant novamente.",
            )
            return render(request, "super_admin/tenant_excluir.html", {"tenant": tenant})

        try:
            tenant.delete()
        except ProtectedError as exc:
            nomes = []
            for obj in exc.protected_objects:
                nomes.append(str(obj))
            lista = "; ".join(nomes[:10])
            if len(nomes) > 10:
                lista += f" ... (+{len(nomes) - 10} mais)"
            messages.error(
                request,
                f"Nao foi possivel excluir o tenant '{tenant.name}' porque "
                f"ele ainda possui objetos relacionados: {lista}. "
                f"Remova esses objetos antes de tentar excluir o tenant novamente.",
            )
            logger.exception("Falha ao excluir tenant %s (ProtectedError)", tenant.id)
            return render(request, "super_admin/tenant_excluir.html", {"tenant": tenant})

        messages.success(request, f"Tenant '{tenant.name}' excluido com sucesso.")
        return redirect("super_admin:portal")

    return render(request, "super_admin/tenant_excluir.html", {"tenant": tenant})


@login_required
@require_http_methods(["GET", "POST"])
def criar_super_user(request):
    """Formulario para criar um novo super user (master)."""
    erro = _requer_super_admin(request)
    if erro:
        return erro

    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        email = request.POST.get("email", "").strip()
        password = request.POST.get("password", "")
        password2 = request.POST.get("password2", "")

        if not username or not email or not password:
            messages.error(request, "Todos os campos sao obrigatorios.")
            return render(request, "super_admin/criar_super_user.html")

        if password != password2:
            messages.error(request, "As senhas nao conferem.")
            return render(request, "super_admin/criar_super_user.html")

        if len(password) < 8:
            messages.error(request, "A senha deve ter pelo menos 8 caracteres.")
            return render(request, "super_admin/criar_super_user.html")

        if User.objects.filter(username=username).exists():
            messages.error(request, "Nome de usuario ja existe.")
            return render(request, "super_admin/criar_super_user.html")

        user = User.objects.create(
            username=username,
            email=email,
            password=make_password(password),
            is_staff=True,
            is_superuser=True,
        )
        messages.success(request, f"Super user '{user.username}' criado com sucesso.")
        return redirect("super_admin:portal")

    return render(request, "super_admin/criar_super_user.html")


@login_required
@require_http_methods(["GET", "POST"])
def resetar_senha(request, user_id):
    """Formulario para resetar senha de um super user."""
    erro = _requer_super_admin(request)
    if erro:
        return erro

    user = get_object_or_404(User, pk=user_id, is_superuser=True)

    if request.method == "POST":
        password = request.POST.get("password", "")
        password2 = request.POST.get("password2", "")

        if not password:
            messages.error(request, "A senha e obrigatoria.")
            return render(request, "super_admin/resetar_senha.html", {"target_user": user})

        if password != password2:
            messages.error(request, "As senhas nao conferem.")
            return render(request, "super_admin/resetar_senha.html", {"target_user": user})

        if len(password) < 8:
            messages.error(request, "A senha deve ter pelo menos 8 caracteres.")
            return render(request, "super_admin/resetar_senha.html", {"target_user": user})

        user.password = make_password(password)
        user.save()
        messages.success(request, f"Senha de '{user.username}' resetada com sucesso.")
        return redirect("super_admin:super_users")

    return render(request, "super_admin/resetar_senha.html", {"target_user": user})


@login_required
@require_http_methods(["GET"])
def super_users(request):
    """Lista de todos os super users."""
    erro = _requer_super_admin(request)
    if erro:
        return erro

    super_users_list = User.objects.filter(is_superuser=True).order_by("username")
    return render(request, "super_admin/super_users.html", {"super_users": super_users_list})
