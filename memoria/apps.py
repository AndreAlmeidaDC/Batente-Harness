"""Configuração do app memoria."""

from django.apps import AppConfig


class MemoriaConfig(AppConfig):
    """App de memória episódica e RAG."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "memoria"
