# TRACE: 008-alta-coesao-baixo-acoplamento | Métricas leves de memória agêntica. | sha256:f38d58aa
"""Métricas leves de memória agêntica.

Usa OpenTelemetry quando disponível; caso contrário, mantém contadores
em memória para inspeção local/testes. Não vaza conteúdo sensível.
"""

from __future__ import annotations

import logging
from collections import Counter
from threading import Lock
from typing import Any

logger = logging.getLogger(__name__)

_LOCK = Lock()
_CONTADORES: Counter[str] = Counter()


def _meter():
    """Retorna meter OTel ou None."""
    try:
        from opentelemetry import metrics

        return metrics.get_meter("harness.memoria_agentica")
    except Exception:
        return None


_METER = None
_INSTRUMENTOS: dict[str, Any] = {}


def _instrumentos() -> dict[str, Any]:
    """Inicializa instrumentos OTel de forma preguiçosa."""
    global _METER
    if _INSTRUMENTOS:
        return _INSTRUMENTOS
    _METER = _meter()
    if _METER is None:
        return _INSTRUMENTOS
    try:
        _INSTRUMENTOS["injecoes"] = _METER.create_counter(
            "memoria.injecoes.total", description="Injeções de memória avaliadas"
        )
        _INSTRUMENTOS["bloqueios"] = _METER.create_counter(
            "memoria.bloqueios.total", description="Bloqueios de memória por política/config"
        )
        _INSTRUMENTOS["quarentena"] = _METER.create_counter(
            "memoria.quarentena.total", description="Itens de memória quarentenados"
        )
        _INSTRUMENTOS["itens_injetados"] = _METER.create_histogram(
            "memoria.itens_injetados", description="Itens injetados por turno"
        )
        _INSTRUMENTOS["itens_recuperados"] = _METER.create_histogram(
            "memoria.itens_recuperados", description="Itens recuperados por turno"
        )
    except Exception:
        logger.debug("Falha ao criar instrumentos OTel de memória", exc_info=True)
        _INSTRUMENTOS.clear()
    return _INSTRUMENTOS


def _inc(nome: str, valor: int = 1, attrs: dict[str, str] | None = None) -> None:
    with _LOCK:
        _CONTADORES[nome] += valor
    inst = _instrumentos().get(nome)
    if inst is not None:
        try:
            inst.add(valor, attributes=attrs or {})
        except Exception:
            logger.debug("Falha ao registrar métrica OTel %s", nome, exc_info=True)


def _observe(nome: str, valor: float, attrs: dict[str, str] | None = None) -> None:
    with _LOCK:
        _CONTADORES[f"{nome}.count"] += 1
        _CONTADORES[f"{nome}.sum"] += int(valor)
    inst = _instrumentos().get(nome)
    if inst is not None:
        try:
            inst.record(valor, attributes=attrs or {})
        except Exception:
            logger.debug("Falha ao registrar histograma OTel %s", nome, exc_info=True)


def registrar_injecao(*, bloqueada: bool, qtd_recuperada: int, qtd_injetada: int) -> None:
    """Registra métricas de uma tentativa de injeção de memória."""
    attrs = {"bloqueada": str(bool(bloqueada)).lower()}
    _inc("injecoes", 1, attrs)
    if bloqueada:
        _inc("bloqueios", 1, attrs)
    _observe("itens_recuperados", float(qtd_recuperada), attrs)
    _observe("itens_injetados", float(qtd_injetada), attrs)


def registrar_quarentena(*, qtd: int = 1) -> None:
    """Registra itens enviados para quarentena."""
    if qtd > 0:
        _inc("quarentena", int(qtd), {"tipo": "conteudo"})


def snapshot_metricas() -> dict[str, int]:
    """Retorna snapshot dos contadores locais (útil para testes/health)."""
    with _LOCK:
        return dict(_CONTADORES)
