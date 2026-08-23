"""Helpers de papel e escopo da interface no-code.

Três papéis derivados do modelo multi_tenant.Employee:
- Super Admin do tenant (`is_tenant_admin`): governa a empresa inteira.
- Supervisor (`is_department_admin`): gere o seu departamento.
- Funcionário: opera chat/inbox dentro do seu departamento.
"""

from multi_tenant.models import Employee


def employee_atual(request):
    """Retorna o Employee do usuário logado (ou None)."""
    if not request.user.is_authenticated:
        return None
    return getattr(request.user, "employee", None)


def e_tenant_admin(request) -> bool:
    """O usuário logado é o Super Admin do tenant."""
    emp = employee_atual(request)
    return bool(emp and emp.is_tenant_admin)


def e_supervisor(request) -> bool:
    """O usuário pode gerenciar departamento (supervisor ou super admin)."""
    emp = employee_atual(request)
    return bool(emp and (emp.is_tenant_admin or emp.is_department_admin))


def departamento_do(request):
    """Departamento do usuário logado (ou None)."""
    emp = employee_atual(request)
    return emp.department if emp else None


def tenant_do(request):
    """Tenant do usuário logado (via employee.department)."""
    dep = departamento_do(request)
    return dep.tenant if dep else None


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
    """Decorator: restringe a view a supervisor/super admin (403 caso contrário)."""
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
    """Templates de agente visíveis ao usuário (tenant, filtrando por papel)."""
    from agente_runtime.models import AgentTemplate

    tenant = tenant_do(request)
    if tenant is None:
        return AgentTemplate.objects.none()
    if e_tenant_admin(request):
        return AgentTemplate.objects.filter(department__tenant=tenant)
    return AgentTemplate.objects.filter(department=departamento_do(request))