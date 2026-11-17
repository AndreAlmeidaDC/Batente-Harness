# TRACE: 008-alta-coesao-baixo-acoplamento | Views para configuração de provedores de email (IMAP/SMTP) por usuário humano. | sha256:e57f204b
# TRACE: 008-alta-coesao-baixo-acoplamento | Views de gestão de EmailConfig por usuário | sha256:pendente
"""Views para configuração de provedores de email (IMAP/SMTP) por usuário humano.

Permite que cada usuário cadastre suas próprias credenciais de email para
habilitar o gatilho EMAIL das tarefas rotineiras dos agentes.
"""

from __future__ import annotations

import logging

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from interface_no_code.models import EmailConfig

logger = logging.getLogger(__name__)


@login_required
def lista(request):
    """Lista as configurações de email do usuário logado."""
    configs = EmailConfig.objects.filter(user=request.user).order_by("-criado_em")
    return render(
        request,
        "interface_no_code/email_config/lista.html",
        {"configs": configs},
    )


@login_required
def novo(request):
    """Cria uma nova configuração de email para o usuário logado."""
    if request.method == "POST":
        provedor = request.POST.get("provedor", "").strip()
        imap_usuario = request.POST.get("imap_usuario", "").strip()
        imap_senha = request.POST.get("imap_senha", "").strip()
        ativo = request.POST.get("ativo") == "on"

        if not provedor or not imap_usuario or not imap_senha:
            messages.error(request, "Informe provedor, usuário e senha.")
            return redirect("interface_no_code:email_config_list")

        provedores_validos = [p[0] for p in EmailConfig.PROVEDORES_EMAIL_CHOICES]
        if provedor not in provedores_validos:
            messages.error(request, f"Provedor '{provedor}' não é válido.")
            return redirect("interface_no_code:email_config_list")

        try:
            config = EmailConfig.objects.create(
                user=request.user,
                provedor=provedor,
                imap_usuario=imap_usuario,
                ativo=ativo,
            )
            config.definir_senha_imap(imap_senha)
            config.save()
            messages.success(request, f"Configuração de email {provedor} criada com sucesso.")
            return redirect("interface_no_code:email_config_list")
        except Exception as exc:  # noqa: BLE001
            logger.exception("Falha ao criar EmailConfig")
            messages.error(request, f"Falha ao criar configuração: {exc}")
            return redirect("interface_no_code:email_config_list")

    return render(
        request,
        "interface_no_code/email_config/form.html",
        {
            "provedores": EmailConfig.PROVEDORES_EMAIL_CHOICES,
            "acao": "Criar",
        },
    )


@login_required
def editar(request, config_id):
    """Edita uma configuração de email existente (apenas a própria)."""
    config = get_object_or_404(EmailConfig, pk=config_id, user=request.user)

    if request.method == "POST":
        provedor = request.POST.get("provedor", "").strip()
        imap_usuario = request.POST.get("imap_usuario", "").strip()
        imap_senha = request.POST.get("imap_senha", "").strip()
        ativo = request.POST.get("ativo") == "on"

        if not provedor or not imap_usuario:
            messages.error(request, "Informe provedor e usuário.")
            return redirect("interface_no_code:email_config_list")

        provedores_validos = [p[0] for p in EmailConfig.PROVEDORES_EMAIL_CHOICES]
        if provedor not in provedores_validos:
            messages.error(request, f"Provedor '{provedor}' não é válido.")
            return redirect("interface_no_code:email_config_list")

        config.provedor = provedor
        config.imap_usuario = imap_usuario
        config.ativo = ativo
        if imap_senha:
            config.definir_senha_imap(imap_senha)
        config.save()
        messages.success(request, f"Configuração de email {provedor} atualizada.")
        return redirect("interface_no_code:email_config_list")

    return render(
        request,
        "interface_no_code/email_config/form.html",
        {
            "config": config,
            "provedores": EmailConfig.PROVEDORES_EMAIL_CHOICES,
            "acao": "Editar",
        },
    )


@require_POST
@login_required
def excluir(request, config_id):
    """Exclui uma configuração de email (apenas a própria)."""
    config = get_object_or_404(EmailConfig, pk=config_id, user=request.user)
    provedor = config.get_provedor_display()
    config.delete()
    messages.success(request, f"Configuração de email {provedor} excluída.")
    return redirect("interface_no_code:email_config_list")
