"""Configuração do app agente_runtime."""

from django.apps import AppConfig


class AgenteRuntimeConfig(AppConfig):
    """App de orquestração do loop do agente."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "agente_runtime"
