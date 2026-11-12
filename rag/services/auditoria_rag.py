# TRACE: 008-alta-coesao-baixo-acoplamento | Auditoria e observabilidade da recuperação RAG (T025). | sha256:ae1c6059
"""Auditoria e observabilidade da recuperação RAG (T025).

Cada recuperação gera um ``EventoRecuperacao`` com identidade de
tenant/agente/sessão, decisão de política, modelo/fingerprint, fontes e IDs
resultantes, latência e status. Conteúdo sensível e segredos são redigidos:
a consulta é truncada e padrões de chave são mascarados; textos de memória,
chunks e chaves nunca entram no evento.

O ``RecuperadorRagEpochDB`` aceita um hook opcional ``ao_recuperar`` (DI
com default ``None``): falha no hook nunca quebra a recuperação.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Callable
from dataclasses import dataclass

logger = logging.getLogger(__name__)

#: Tamanho máximo da consulta redigida no evento (suficiente p/ triagem).
LIMITE_CONSULTA_REDIGIDA = 120

_PADROES_SEGREDO = (
    re.compile(r"sk-[A-Za-z0-9_\-]{8,}"),
    re.compile(r"Bearer\s+[A-Za-z0-9_\-\.~+/=]{8,}", re.IGNORECASE),
    re.compile(r"(?i)(api[_-]?key|token|senha|password)\s*[:=]\s*\S+"),
)


@dataclass(frozen=True)
class EventoRecuperacao:
    """Evidência auditável de uma recuperação, sem conteúdo sensível."""

    tenant_id: str
    agente_id: str
    sessao_id: str
    consulta_redigida: str
    decisao_politica: str
    modelo: str
    fingerprint: str
    fontes: tuple[str, ...]
    ids_resultado: tuple[str, ...]
    latencia_ms: float
    status: str
    erro: str = ""


def redigir_consulta(consulta: str) -> str:
    """Trunca e mascara segredos da consulta para o evento de auditoria."""
    texto = consulta.strip()
    for padrao in _PADROES_SEGREDO:
        texto = padrao.sub("[REDIGIDO]", texto)
    if len(texto) > LIMITE_CONSULTA_REDIGIDA:
        texto = texto[:LIMITE_CONSULTA_REDIGIDA]
    return texto


def registrar_recuperacao(
    *,
    tenant_id: str,
    agente_id: str,
    sessao_id: str,
    consulta: str,
    decisao_politica: str,
    modelo: str,
    fingerprint: str,
    fontes: tuple[str, ...],
    ids_resultado: tuple[str, ...],
    latencia_ms: float,
    status: str,
    erro: str = "",
    emissor: Callable[[EventoRecuperacao], None] | None = None,
) -> EventoRecuperacao:
    """Monta o evento redigido e o entrega ao emissor (log por padrão).

    Args:
        emissor: destino do evento (persistência/OTEL); ``None`` registra
            em log sem conteúdo sensível.

    Returns:
        O evento montado (para testes e encadeamento).
    """
    evento = EventoRecuperacao(
        tenant_id=str(tenant_id),
        agente_id=str(agente_id),
        sessao_id=str(sessao_id),
        consulta_redigida=redigir_consulta(consulta),
        decisao_politica=str(decisao_politica),
        modelo=str(modelo),
        fingerprint=str(fingerprint),
        fontes=tuple(fontes),
        ids_resultado=tuple(str(rid) for rid in ids_resultado),
        latencia_ms=float(latencia_ms),
        status=str(status),
        erro=str(erro),
    )
    if emissor is None:
        logger.info(
            "RAG recuperacao tenant=%s agente=%s sessao=%s fontes=%s "
            "resultados=%d latencia_ms=%.1f status=%s",
            evento.tenant_id,
            evento.agente_id,
            evento.sessao_id,
            ",".join(evento.fontes),
            len(evento.ids_resultado),
            evento.latencia_ms,
            evento.status,
        )
    else:
        emissor(evento)
    return evento


__all__ = [
    "LIMITE_CONSULTA_REDIGIDA",
    "EventoRecuperacao",
    "redigir_consulta",
    "registrar_recuperacao",
]
