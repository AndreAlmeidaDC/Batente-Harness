# TRACE: 008-alta-coesao-baixo-acoplamento | Configuração do app verificacao. | sha256:3c4f3e8e
"""Configuração do app verificacao."""

from django.apps import AppConfig


class VerificacaoConfig(AppConfig):
    """App de verificação de artefatos gerados pelo agente."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "verificacao"
