# TRACE: 008-alta-coesao-baixo-acoplamento | Views auth: registro e autenticação | sha256:b2c3d4e5
"""Views de autenticação e onboarding.

Este módulo contém views relacionadas ao onboarding e registro de novos tenants.
Responsabilidade: Onboarding inicial, criação de tenant, departamento e super admin.
"""

from __future__ import annotations

from django.contrib import messages
from django.contrib.auth import login as login_usuario
from django.shortcuts import redirect, render

from interface_no_code.forms import OnboardingForm


def registro(request):
    """Onboarding: cria a empresa (tenant) com plano, departamento e super admin."""
    if request.user.is_authenticated:
        return redirect("interface_no_code:home")

    form = OnboardingForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.executar()
        login_usuario(request, user)
        messages.success(request, "Empresa criada. Bem-vindo ao Harness Base!")
        return redirect("interface_no_code:home")

    return render(request, "interface_no_code/registro.html", {"form": form})