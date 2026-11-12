# TRACE: 008-alta-coesao-baixo-acoplamento | Configuração do app ferramentas. | sha256:7b3ee624
"""Configuração do app ferramentas."""

from django.apps import AppConfig


class FerramentasConfig(AppConfig):
    """App de ferramentas built-in e integração MCP."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "ferramentas"
