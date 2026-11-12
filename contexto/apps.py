# TRACE: 008-alta-coesao-baixo-acoplamento | Configuração do app contexto. | sha256:46c8d8aa
"""Configuração do app contexto."""

from django.apps import AppConfig


class ContextoConfig(AppConfig):
    """App do pipeline de contexto e compactação."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "contexto"
