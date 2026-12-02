# TRACE: 008-alta-coesao-baixo-acoplamento | Configuração do app interface_no_code. | sha256:ee98c119
"""Configuração do app interface_no_code."""

from django.apps import AppConfig


class InterfaceNoCodeConfig(AppConfig):
    """App da interface no-code, inbox de aprovação e billing hub."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "interface_no_code"
