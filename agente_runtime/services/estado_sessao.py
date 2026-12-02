# TRACE: 008-alta-coesao-baixo-acoplamento | Transições de estado de ''AgentSession'' com claim atômico (T126). | sha256:e30e8007
"""Transições de estado de ``AgentSession`` com claim atômico (T126).

Toda sessão precisa terminar em estado observável (``COMPLETED`` ou
``FAILED``). As mutações usam ``filter(...).update(...)`` para evitar
race com a task em voo e com o sweeper de sessões presas.
"""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Final

from django.db import transaction
from django.utils import timezone

logger = logging.getLogger(__name__)

ESTADOS_NAO_TERMINAIS: Final[frozenset[str]] = frozenset({"RUNNING", "WAITING_FOR_APPROVAL"})
ESTADOS_TERMINAIS: Final[frozenset[str]] = frozenset({"COMPLETED", "FAILED"})

# TTL do sweeper (segundos): aprovação parada e sessão sem progresso.
# P2 (revisão Reversa fase 5): 72h = 3 dias corridos para decisão humana.
TTL_APROVACAO_S: Final[int] = 72 * 60 * 60
TTL_RUNNING_PRESO_S: Final[int] = 24 * 60 * 60


def finalizar_sessao(sessao_id, status: str, motivo: str = "") -> bool:
    """Finaliza a sessão de forma atômica a partir de um estado não-terminal.

    Args:
        sessao_id: pk da ``AgentSession``.
        status: ``COMPLETED`` ou ``FAILED``.
        motivo: texto curto gravado em ``state_data['terminal_motivo']``.

    Returns:
        ``True`` se a transição ocorreu; ``False`` se a sessão já era
        terminal, não existe ou o status de destino é inválido.
    """
    if status not in ESTADOS_TERMINAIS:
        raise ValueError(f"Status terminal inválido: {status!r}")

    with transaction.atomic():
        from agente_runtime.models import AgentSession

        try:
            sessao = AgentSession.objects.select_for_update().get(pk=sessao_id)
        except AgentSession.DoesNotExist:
            logger.warning("finalizar_sessao: sessao %s nao encontrada", sessao_id)
            return False

        if sessao.status in ESTADOS_TERMINAIS:
            logger.info(
                "finalizar_sessao ignorado (ja terminal): sessao=%s status=%s",
                str(sessao_id)[:8],
                sessao.status,
            )
            return False

        agora = timezone.now()
        state_data = dict(sessao.state_data or {})
        if motivo:
            state_data["terminal_motivo"] = motivo

        afetadas = AgentSession.objects.filter(
            pk=sessao_id, status__in=ESTADOS_NAO_TERMINAIS
        ).update(status=status, finished_at=agora, state_data=state_data)
        if afetadas != 1:
            logger.info(
                "finalizar_sessao claim perdido: sessao=%s status_alvo=%s",
                str(sessao_id)[:8],
                status,
            )
            return False

        logger.info(
            "finalizar_sessao: sessao=%s status=%s motivo=%s",
            str(sessao_id)[:8],
            status,
            motivo or "-",
        )
        return True


def reabrir_para_retry(sessao_id) -> bool:
    """Reabre uma sessão ``FAILED`` para ``RUNNING`` (retry do usuário).

    Claim CAS: só uma transição ``FAILED -> RUNNING`` por vez; limpa
    ``finished_at`` para o observador de custo e o polling enxergarem
    progresso novo.
    """
    from agente_runtime.models import AgentSession

    afetadas = AgentSession.objects.filter(pk=sessao_id, status="FAILED").update(
        status="RUNNING",
        finished_at=None,
    )
    if afetadas != 1:
        logger.info("reabrir_para_retry ignorado: sessao=%s", str(sessao_id)[:8])
        return False
    logger.info("reabrir_para_retry: sessao=%s -> RUNNING", str(sessao_id)[:8])
    return True


def reabrir_para_continuacao(sessao_id) -> bool:
    """Reabre uma sessão terminal para ``RUNNING`` (nova mensagem, T160).

    Claim CAS ``terminal -> RUNNING``: sessão ``COMPLETED``/``FAILED`` que
    recebe outra mensagem volta a executar na mesma sessão. Sem a
    reabertura, a guarda de imutabilidade de ``_persistir`` descarta o
    resultado do grafo (estado antigo preservado). Sessão não-terminal
    não é alterada (``False`` — a task pode seguir: já está em execução).

    Args:
        sessao_id: pk da ``AgentSession``.

    Returns:
        ``True`` se a transição ocorreu; ``False`` se a sessão não era
        terminal (não há nada a reabrir).
    """
    from agente_runtime.models import AgentSession

    afetadas = AgentSession.objects.filter(pk=sessao_id, status__in=ESTADOS_TERMINAIS).update(
        status="RUNNING", finished_at=None
    )
    if afetadas != 1:
        logger.info("reabrir_para_continuacao ignorado: sessao=%s", str(sessao_id)[:8])
        return False
    logger.info("reabrir_para_continuacao: sessao=%s -> RUNNING", str(sessao_id)[:8])
    return True


def expirar_sessoes_presas(
    *,
    ttl_aprovacao_s: int = TTL_APROVACAO_S,
    ttl_running_s: int = TTL_RUNNING_PRESO_S,
) -> dict[str, int]:
    """Sweeper (T126): marca sessões presas em estado não-terminal como ``FAILED``.

    - ``WAITING_FOR_APPROVAL`` sem decisão há mais de ``ttl_aprovacao_s``.
    - ``RUNNING`` sem ``finished_at`` e com ``created_at`` além de
      ``ttl_running_s`` (rede de segurança; o Celery soft_time_limit cobre o caso comum).

    Returns:
        Contagem de linhas atualizadas por categoria.
    """
    from agente_runtime.models import AgentSession

    agora = timezone.now()
    corte_aprovacao = agora - timedelta(seconds=ttl_aprovacao_s)
    corte_running = agora - timedelta(seconds=ttl_running_s)

    with transaction.atomic():
        expiradas = 0
        pendentes = list(
            AgentSession.objects.select_for_update()
            .filter(status="WAITING_FOR_APPROVAL", created_at__lt=corte_aprovacao)
            .values_list("pk", flat=True)
        )
        for pk in pendentes:
            if finalizar_sessao(pk, "FAILED", "aprovação expirada (sweeper)"):
                expiradas += 1

        presas = 0
        stuck_ids = list(
            AgentSession.objects.select_for_update()
            .filter(
                status="RUNNING",
                finished_at__isnull=True,
                created_at__lt=corte_running,
            )
            .values_list("pk", flat=True)
        )
        for pk in stuck_ids:
            if finalizar_sessao(pk, "FAILED", "sessão RUNNING presa (sweeper)"):
                presas += 1

    if expiradas or presas:
        logger.warning(
            "Sweeper de sessões: expiradas_aprovacao=%d presas_running=%d",
            expiradas,
            presas,
        )
    return {"expiradas_aprovacao": expiradas, "presas_running": presas}
