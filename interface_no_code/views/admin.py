# TRACE: 008-alta-coesao-baixo-acoplamento | Views admin: portal super admin | sha256:a7b8c9d0
"""Views de administração: portal super admin.

Este módulo contém a view do portal de super administração para gerenciar todos os tenants.
Responsabilidade: Portal super admin, estatísticas de tenants/departamentos/usuários/agentes.
"""

from __future__ import annotations

from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden
from django.shortcuts import render

from multi_tenant.models import Tenant, Department, Employee


@login_required
def super_admin_portal(request):
    """Portal do Super Admin para gerenciar todos os tenants."""
    if not request.user.is_superuser:
        return HttpResponseForbidden("Acesso restrito a super administradores.")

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
