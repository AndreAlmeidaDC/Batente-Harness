# TRACE: 008-alta-coesao-baixo-acoplamento | Views utils: helpers compartilhados | sha256:a1b2c3d4
"""Helpers compartilhados entre views da interface no-code.

Este módulo contém helpers utilitários compartilhados entre as views.
Responsabilidade: Helpers de tenant, employee, decorators.
"""

from __future__ import annotations

import logging
from types import SimpleNamespace

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404

logger = logging.getLogger(__name__)


def get_tenant_or_403(request):
    """Obtém tenant da request ou retorna erro 403."""
    tenant = getattr(request, "tenant", None)
    if tenant is None:
        return JsonResponse({"error": "Tenant não resolvido"}, status=403)
    return tenant


def get_employee_or_403(request):
    """Obtém employee da request ou retorna erro 403."""
    employee = getattr(request.user, "employee", None)
    if employee is None:
        return None
    return employee


def tenant_required(view_func):
    """Decorator que exige tenant resolvido."""

    def wrapper(request, *args, **kwargs):
        tenant = get_tenant_or_403(request)
        if isinstance(tenant, JsonResponse):
            return tenant
        return view_func(request, *args, **kwargs)

    return login_required(wrapper)
