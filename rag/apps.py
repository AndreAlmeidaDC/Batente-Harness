# TRACE: 008-alta-coesao-baixo-acoplamento | Configuração do app rag. | sha256:4b50d43d
"""Configuração do app de RAG híbrido (vetor + grafo).

O modelo de embeddings NÃO é pré-carregado no ``ready()`` para não travar
o boot do Django quando não há disco ou rede suficiente (ex.: 2,2 GB do
modelo e5-large em ambiente com disco limitado). O carregamento ocorre na
primeira chamada a ``rag.embeddings.gerar_embeddings()``, com cache em
memória após o sucesso.

Variável de ambiente:
    RAG_PRECARREGAR_MODELO — quando "true" (apenas dev/teste), dispara o
    pré-carregamento no ready(). Default: falso.
"""

import logging

from django.apps import AppConfig

logger = logging.getLogger(__name__)


class RagConfig(AppConfig):
    """App de RAG híbrido (vetor + grafo)."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "rag"
    verbose_name = "RAG Híbrido"

    def ready(self) -> None:
        """Boot da aplicação.

        Opcionalmente pré-carrega o modelo local se ``RAG_PRECARREGAR_MODELO=true``
        (somente dev/teste). Em produção o carregamento é lazy, na primeira
        chamada de embeddings, para evitar falha de boot por falta de disco
        ou rede.
        """
        import os

        if os.environ.get("RAG_PRECARREGAR_MODELO", "").strip().lower() == "true":
            try:
                from rag.embeddings import _obter_modelo_local

                _obter_modelo_local("intfloat/multilingual-e5-large")
                logger.info("RAG: modelo de embeddings pre-carregado com sucesso")
            except Exception as exc:  # noqa: BLE001
                logger.warning("RAG: falha ao pre-carregar modelo de embeddings: %s", exc)
