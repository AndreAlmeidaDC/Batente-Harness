# TRACE: 008-alta-coesao-baixo-acoplamento | Configuração do app permissoes. | sha256:353dba68
"""Configuração do app permissoes."""

from django.apps import AppConfig


class PermissoesConfig(AppConfig):
    """App de segurança zero-trust, sandbox e auditoria."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "permissoes"
