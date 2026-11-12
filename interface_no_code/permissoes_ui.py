# TRACE: 008-alta-coesao-baixo-acoplamento | Helpers de papel e escopo da interface no-code. | sha256:e83761ce
"""Helpers de papel e escopo da interface no-code.

Papéis derivados de ``multi_tenant.Employee`` e da matriz executável
``multi_tenant.papeis``:

- Super Admin da PME (``is_tenant_admin``): toda a empresa.
- Admin da matriz: matriz + filiais subordinadas (papel ``admin_matriz``).
- Supervisor de filial/departamento (``is_department_admin``): o próprio department.
- Funcionário: chat/inbox no próprio department.
"""

from multi_tenant.papeis import Capacidade, departments_no_escopo, papel_do, pode

__all__ = [
    "Capacidade",
    "departamento_do",
    "departments_no_escopo",
    "e_admin_matriz",
    "e_supervisor",
    "e_tenant_admin",
    "employee_atual",
    "pode",
    "papel_do",
    "pode_capacidade",
    "requerir_supervisor",
    "requerir_tenant_admin",
    "scoped_templates",
    "tenant_do",
]


def employee_atual(request):
    """Retorna o Employee do usuário logado (ou None)."""
    if not request.user.is_authenticated:
        return None
    return getattr(request.user, "employee", None)


def e_tenant_admin(request) -> bool:
    """O usuário logado é o Super Admin do tenant."""
    emp = employee_atual(request)
    return bool(emp and emp.is_tenant_admin)


def e_admin_matriz(request) -> bool:
    """O usuário administra a matriz (matriz + filiais subordinadas)."""
    from multi_tenant.papeis import Papel

    return papel_do(employee_atual(request)) == Papel.ADMIN_MATRIZ


def e_supervisor(request) -> bool:
    """O usuário pode gerenciar departamento (supervisor, admin matriz ou super admin).

    O `is_superuser` da plataforma vence antes de qualquer vínculo: ele é
    superior a todo admin de tenant e, como vem de `createsuperuser`,
    frequentemente não tem registro `Employee`. Sem isso, o super admin era
    barrado em telas de gestão (auditoria, A2A, governança) enquanto o portal
    `super_admin` o aceitava — mesma regra do Django, aplicada aqui.
    """
    if getattr(getattr(request, "user", None), "is_superuser", False):
        return True

    from multi_tenant.papeis import Papel

    emp = employee_atual(request)
    if emp is None:
        return False
    if emp.is_tenant_admin or emp.is_department_admin:
        return True
    return papel_do(emp) == Papel.ADMIN_MATRIZ


def departamento_do(request):
    """Departamento do usuário logado (ou None)."""
    emp = employee_atual(request)
    return emp.department if emp else None


def tenant_do(request):
    """Tenant do usuário logado (via employee.department)."""
    dep = departamento_do(request)
    return dep.tenant if dep else None


def pode_capacidade(request, capacidade: Capacidade | str) -> bool:
    """True se o usuário logado tem a capacidade na matriz de permissões."""
    return pode(employee_atual(request), capacidade)


def requerir_tenant_admin(view_func):
    """Decorator: restringe a view ao Super Admin do tenant (403 caso contrário)."""
    from functools import wraps

    from django.contrib.auth.decorators import login_required
    from django.http import HttpResponseForbidden

    @login_required
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not e_tenant_admin(request):
            return HttpResponseForbidden("Acesso restrito ao Super Admin da empresa.")
        return view_func(request, *args, **kwargs)

    return wrapper


def requerir_supervisor(view_func):
    """Decorator: restringe a view a supervisor/admin matriz/super admin (403 caso contrário)."""
    from functools import wraps

    from django.contrib.auth.decorators import login_required
    from django.http import HttpResponseForbidden

    @login_required
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not e_supervisor(request):
            return HttpResponseForbidden("Acesso restrito a supervisores do departamento.")
        return view_func(request, *args, **kwargs)

    return wrapper


def scoped_templates(request):
    """Templates de agente visíveis ao usuário (tenant/matriz/filial/departamento)."""
    from agente_runtime.models import AgentTemplate

    tenant = tenant_do(request)
    if tenant is None:
        return AgentTemplate.objects.none()
    if e_tenant_admin(request):
        return AgentTemplate.objects.filter(department__tenant=tenant)
    emp = employee_atual(request)
    depts = departments_no_escopo(emp)
    if not depts:
        return AgentTemplate.objects.none()
    return AgentTemplate.objects.filter(department__in=depts)
