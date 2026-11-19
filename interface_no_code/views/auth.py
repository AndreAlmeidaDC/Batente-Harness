# TRACE: 008-alta-coesao-baixo-acoplamento | `registro` (onboarding) | sha256:8f2638dd
"""Views de autenticação e onboarding.

Este módulo contém views relacionadas ao onboarding e registro de novos tenants.
Responsabilidade: Onboarding inicial, criação de tenant, departamento e super admin.
"""

from __future__ import annotations

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login as login_usuario
from django.contrib.auth.views import LoginView as LoginBase
from django.http import HttpResponse
from django.shortcuts import redirect, render

from interface_no_code.forms import OnboardingForm
from permissoes.throttle import ip_do_request, limpar_tentativas, tentativa_permitida


class LoginComLimite(LoginBase):
    """Login com throttle por IP (item 23): 5 falhas em 5 min → 429.

    Sucesso zera a contagem; falhas consecutivas são limitadas sem depender
    de biblioteca externa (contador em cache).
    """

    template_name = "interface_no_code/login.html"

    def form_invalid(self, form):
        ip = ip_do_request(self.request)
        if not tentativa_permitida("login", ip):
            return HttpResponse(
                "Muitas tentativas de login. Aguarde alguns minutos e tente novamente.",
                status=429,
            )
        return super().form_invalid(form)

    def form_valid(self, form):
        limpar_tentativas("login", ip_do_request(self.request))
        return super().form_valid(form)


def registro(request):
    """Onboarding: cria a empresa (tenant) com plano, departamento e super admin.

    Nasce com plano ``PENDING`` (aguardando pagamento — item 23) e o POST é
    limitado por IP para conter abuso do cadastro público.
    """
    if request.user.is_authenticated:
        return redirect("interface_no_code:home")

    if request.method == "POST" and not tentativa_permitida("registro", ip_do_request(request)):
        return HttpResponse(
            "Muitas tentativas de cadastro. Aguarde alguns minutos e tente novamente.",
            status=429,
        )

    form = OnboardingForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.executar()
        login_usuario(request, user)
        limpar_tentativas("registro", ip_do_request(request))
        messages.success(
            request,
            f"Empresa criada. Bem-vindo ao {settings.SITE_NOME}! {settings.SITE_SLOGAN_INFORMAL}",
        )
        return redirect("interface_no_code:home")

    return render(request, "interface_no_code/registro.html", {"form": form})
