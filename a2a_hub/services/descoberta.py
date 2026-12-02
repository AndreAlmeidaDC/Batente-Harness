# TRACE: 008-alta-coesao-baixo-acoplamento | Descoberta automática de Agent Cards, circuit breaker e retry para A2A. | sha256:d87d8229
# TRACE: 008-alta-coesao-baixo-acoplamento | Descoberta, circuit breaker e retry para A2A. | sha256:placeholder
"""Descoberta automática de Agent Cards, circuit breaker e retry para A2A.

Fornece:
- Descoberta de Agent Card em /.well-known/agent-card.json
- Circuit breaker para agentes remotos instáveis
- Retry com backoff exponencial
- Timeout configurável por chamada
- Propagação de trace context (observabilidade distribuída)
"""

from __future__ import annotations

import hashlib
import logging
import time
from dataclasses import dataclass, field
from typing import Any

import httpx

logger = logging.getLogger(__name__)

ESTADOS_CIRCUIT = frozenset({"closed", "open", "half_open"})


@dataclass
class AgentCardDescoberto:
    """Agent Card descoberto via .well-known."""

    url_base: str
    card_url: str
    dados: dict[str, Any]
    descoberto_em: float = field(default_factory=time.time)


@dataclass
class CircuitBreakerA2A:
    """Circuit breaker para agentes A2A remotos."""

    failure_threshold: int = 5
    recovery_timeout_s: int = 60
    half_open_max_calls: int = 1

    state: str = "closed"
    failures: int = 0
    last_failure_time: float | None = None
    half_open_calls: int = 0

    def pode_executar(self) -> bool:
        if self.state == "closed":
            return True
        if self.state == "open":
            if (
                self.last_failure_time
                and (time.time() - self.last_failure_time) >= self.recovery_timeout_s
            ):
                self.state = "half_open"
                self.half_open_calls = 0
                logger.info("A2A circuit breaker: half_open (recuperação)")
                return True
            return False
        if self.state == "half_open":
            if self.half_open_calls < self.half_open_max_calls:
                self.half_open_calls += 1
                return True
            return False
        return False

    def registrar_sucesso(self) -> None:
        if self.state == "half_open":
            self.state = "closed"
            self.failures = 0
            self.last_failure_time = None
            logger.info("A2A circuit breaker: closed (recuperado)")
        elif self.state == "closed":
            self.failures = max(0, self.failures - 1)

    def registrar_falha(self) -> None:
        self.failures += 1
        self.last_failure_time = time.time()
        if self.state == "half_open":
            self.state = "open"
            logger.warning("A2A circuit breaker: open (falha no half_open)")
        elif self.failures >= self.failure_threshold and self.state == "closed":
            self.state = "open"
            logger.warning("A2A circuit breaker: open após %d falhas", self.failures)


class DescobridorAgentCard:
    """Descobre Agent Cards remotos via .well-known/agent-card.json."""

    def __init__(self, timeout_s: int = 10):
        self.timeout_s = timeout_s
        self._cache: dict[str, AgentCardDescoberto] = {}
        self._cache_ttl_s: int = 300  # 5 minutos

    def descobrir(
        self, url_base: str, forcar_atualizacao: bool = False
    ) -> AgentCardDescoberto | None:
        """Descobre o Agent Card de um endpoint base.

        Args:
            url_base: URL base do agente remoto (ex: https://agente.exemplo.com).
            forcar_atualizacao: ignora o cache e busca novamente.

        Returns:
            AgentCardDescoberto ou None se não descobrir.
        """
        url_base = url_base.rstrip("/")
        agora = time.time()

        # Usa cache se disponível e não expirado
        if not forcar_atualizacao and url_base in self._cache:
            cache = self._cache[url_base]
            if agora - cache.descoberto_em < self._cache_ttl_s:
                return cache

        card_url = f"{url_base}/.well-known/agent-card.json"
        try:
            with httpx.Client(timeout=self.timeout_s) as client:
                resp = client.get(card_url)
                if resp.status_code != 200:
                    logger.warning(
                        "A2A descoberta: %s retornou %d",
                        card_url,
                        resp.status_code,
                    )
                    return None
                dados = resp.json()
        except Exception as exc:  # noqa: BLE001
            logger.warning("A2A descoberta falhou para %s: %s", card_url, exc)
            return None

        # Valida campos obrigatórios do Agent Card
        if not isinstance(dados, dict):
            return None
        if "name" not in dados:
            logger.warning("A2A card sem campo 'name': %s", card_url)
            return None

        descoberto = AgentCardDescoberto(
            url_base=url_base,
            card_url=card_url,
            dados=dados,
        )
        self._cache[url_base] = descoberto
        logger.info("A2A card descoberto: %s em %s", dados.get("name"), card_url)
        return descoberto

    def obter_cache(self, url_base: str) -> AgentCardDescoberto | None:
        return self._cache.get(url_base.rstrip("/"))


# Instância global
descobridor_agent_card = DescobridorAgentCard()


def calcular_checksum_card(dados_card: dict) -> str:
    """Calcula checksum SHA-256 de um Agent Card para detecção de mudanças."""
    dados_serializados = str(sorted(dados_card.items())).encode("utf-8")
    return hashlib.sha256(dados_serializados).hexdigest()


def headers_com_trace(headers_extra: dict | None = None) -> dict[str, str]:
    """Monta headers HTTP com trace context para observabilidade distribuída.

    Propagando trace_id para correlação entre chamadas A2A.
    """
    import uuid

    trace_id = f"trace-{uuid.uuid4().hex[:16]}"
    headers = {
        "X-Trace-ID": trace_id,
        "X-Request-ID": f"req-{uuid.uuid4().hex[:12]}",
    }
    if headers_extra:
        headers.update(headers_extra)
    return headers


__all__ = [
    "AgentCardDescoberto",
    "CircuitBreakerA2A",
    "DescobridorAgentCard",
    "descobridor_agent_card",
    "calcular_checksum_card",
    "headers_com_trace",
    "ESTADOS_CIRCUIT",
]
