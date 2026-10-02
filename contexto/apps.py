"""Configuração do app contexto."""

from django.apps import AppConfig


class ContextoConfig(AppConfig):
    """App do pipeline de contexto e compactação."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "contexto"
