"""Configuração do app verificacao."""

from django.apps import AppConfig


class VerificacaoConfig(AppConfig):
    """App de verificação de artefatos gerados pelo agente."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "verificacao"
