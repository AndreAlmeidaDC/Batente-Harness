# TRACE: 008-alta-coesao-baixo-acoplamento | Tasks Celery do app permissões — ciclo de vida de sandbox (T136). | sha256:75976cef
"""Tasks Celery do app permissões — ciclo de vida de sandbox (T136).

A docstring de ``permissoes.sandbox`` promete destruição garantida "via job
de limpeza se necessário"; esta é essa task (agendada no ``CELERY_BEAT_SCHEDULE``).
"""

from __future__ import annotations

import logging
from datetime import timedelta

from celery import shared_task
from django.utils import timezone

logger = logging.getLogger(__name__)


@shared_task(name="permissoes.tasks.limpar_sandboxes_orfas")
def limpar_sandboxes_orfas(idade_minima_minutos: int = 60) -> int:
    """Destroi instâncias provisionadas mais velhas que o limite (best-effort).

    Args:
        idade_minima_minutos: idade mínima da instância para ser destruída.

    Returns:
        Quantidade de instâncias destruídas nesta execução.
    """
    from permissoes.models import SandboxInstance
    from permissoes.sandbox import SandboxIndisponivel, obter_sandbox

    limite = timezone.now() - timedelta(minutes=idade_minima_minutos)
    pendentes = list(
        SandboxInstance.objects.filter(status="provisioned", provisioned_at__lt=limite)
    )
    if not pendentes:
        return 0
    try:
        sandbox = obter_sandbox()
    except SandboxIndisponivel as exc:
        logger.warning("Limpeza de sandbox pulada (provedor indisponível): %s", exc)
        return 0
    destruidas = 0
    for instancia in pendentes:
        try:
            sandbox.destruir(instancia.instance_id)
            destruidas += 1
        except (SandboxIndisponivel, OSError) as exc:
            logger.warning("Sandbox %s não destruída: %s", instancia.instance_id, exc)
            break
    return destruidas
