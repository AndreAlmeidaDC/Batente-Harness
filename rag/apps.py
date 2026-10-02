"""Configuração do app rag."""

import logging

from django.apps import AppConfig

logger = logging.getLogger(__name__)


class RagConfig(AppConfig):
    """App de RAG híbrido (vetor + grafo)."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "rag"
    verbose_name = "RAG Híbrido"

    def ready(self):
        """Pre-carrega modelo de embeddings para evitar cold start de ~12s."""
        try:
            from rag.embeddings import _obter_modelo_local

            _obter_modelo_local("intfloat/multilingual-e5-large")
            logger.info("RAG: modelo de embeddings pre-carregado com sucesso")
        except Exception as exc:  # noqa: BLE001
            logger.warning("RAG: falha ao pre-carregar modelo de embeddings: %s", exc)
