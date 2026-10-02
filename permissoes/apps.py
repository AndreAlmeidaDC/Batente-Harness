"""Configuração do app permissoes."""

from django.apps import AppConfig


class PermissoesConfig(AppConfig):
    """App de segurança zero-trust, sandbox e auditoria."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "permissoes"
