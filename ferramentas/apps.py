"""Configuração do app ferramentas."""

from django.apps import AppConfig


class FerramentasConfig(AppConfig):
    """App de ferramentas built-in e integração MCP."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "ferramentas"
