# TRACE: 008-alta-coesao-baixo-acoplamento | Tasks Celery do app RAG — recuperação de PENDING órfãos (T144). | sha256:f673bdb2
"""Tasks Celery do app RAG — recuperação de PENDING órfãos (T144).

Contrato terminal dos documentos: ``PENDING`` só existe enquanto a
indexação roda; se o processo morrer no meio, esta task converte o
registro antigo em ``FAILED`` com motivo claro.
"""

from __future__ import annotations

import logging
from datetime import timedelta

from celery import shared_task
from django.utils import timezone

logger = logging.getLogger(__name__)


@shared_task(name="rag.tasks.marcar_pendentes_obsoletos")
def marcar_pendentes_obsoletos(idade_minima_minutos: int = 30) -> int:
    """Marca documentos ``PENDING`` antigos como ``FAILED`` (T144).

    O upload síncrono coloca o documento em ``INDEXED``/``FAILED`` na
    mesma chamada; um ``PENDING`` que sobrevive ao limite indica processo
    morto no meio da indexação (o arquivo temporário já não existe).

    Args:
        idade_minima_minutos: idade mínima do documento para ser marcado.

    Returns:
        Quantidade de documentos marcados nesta execução.
    """
    from rag.models import RagDocumento

    limite = timezone.now() - timedelta(minutes=idade_minima_minutos)
    atualizados = RagDocumento.objects.filter(status="PENDING", created_at__lte=limite).update(
        status="FAILED",
        erro="Processamento interrompido (PENDING obsoleto). Reenvie o arquivo.",
    )
    if atualizados:
        logger.warning(
            "RAG: %d documento(s) PENDING obsoleto(s) marcados como FAILED",
            atualizados,
        )
    return atualizados
