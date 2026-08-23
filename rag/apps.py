"""Configuração do app rag."""

from django.apps import AppConfig


class RagConfig(AppConfig):
    """App de RAG híbrido (vetor + grafo)."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "rag"
    verbose_name = "RAG Híbrido"