# TRACE: 008-alta-coesao-baixo-acoplamento | Rate limit por sessão (tenant_id, session_id) para tools os_arquivo. | sha256:9b905f6e
# TRACE: 008-alta-coesao-baixo-acoplamento | Rate limit por sessão para tools os_arquivo. | sha256:pendente
"""Rate limit por sessão (tenant_id, session_id) para tools os_arquivo.

Usa Redis quando disponível (compartilhado entre workers), com fallback para
memória local em desenvolvimento. Exceder o limite levanta PermissaoNegada e
registra SecurityEvent (best-effort).
"""

from __future__ import annotations

import logging
import time

from django.conf import settings

logger = logging.getLogger(__name__)

# Limite padrão: 60 operações por janela de 60 segundos.
DEFAULT_MAX_OPERACOES = 60
DEFAULT_JANELA_SEGUNDOS = 60


class RateLimitExcedido(Exception):
    """Rate limit excedido para a sessão."""


class _RateLimitLocal:
    """Implementação em memória (desenvolvimento / teste)."""

    def __init__(self) -> None:
        self._contadores: dict[str, list[float]] = {}

    def verificar(
        self,
        chave: str,
        max_operacoes: int,
        janela_segundos: int,
    ) -> bool:
        agora = time.time()
        janela_inicio = agora - janela_segundos
        timestamps = self._contadores.get(chave, [])
        # Mantém apenas timestamps dentro da janela
        validos = [t for t in timestamps if t > janela_inicio]
        if len(validos) >= max_operacoes:
            return False
        validos.append(agora)
        self._contadores[chave] = validos
        return True

    def resetar(self, chave: str) -> None:
        self._contadores.pop(chave, None)


class _RateLimitRedis:
    """Implementação em Redis (produção). Usa sorted set com janela deslizante."""

    def __init__(self) -> None:
        try:
            import redis  # type: ignore

            url = getattr(settings, "REDIS_URL", None) or "redis://localhost:6379/0"
            self._cliente = redis.Redis.from_url(url, decode_responses=True)
            self._cliente.ping()
        except Exception as exc:  # noqa: BLE001
            logger.warning("Redis indisponível para rate limit, fallback memória: %s", exc)
            self._cliente = None
            self._local = _RateLimitLocal()

    def verificar(
        self,
        chave: str,
        max_operacoes: int,
        janela_segundos: int,
    ) -> bool:
        if self._cliente is None:
            return self._local.verificar(chave, max_operacoes, janela_segundos)

        agora = time.time()
        janela_inicio = agora - janela_segundos
        pipe = self._cliente.pipeline()
        # Remove entradas fora da janela
        pipe.zremrangebyscore(chave, 0, janela_inicio)
        # Conta entradas dentro da janela
        pipe.zcard(chave)
        resultados = pipe.execute()
        count = resultados[1]
        if count >= max_operacoes:
            return False
        # Adiciona timestamp atual
        pipe.zadd(chave, {str(agora): agora})
        pipe.expire(chave, janela_segundos + 1)
        pipe.execute()
        return True

    def resetar(self, chave: str) -> None:
        if self._cliente is not None:
            self._cliente.delete(chave)
        else:
            self._local.resetar(chave)


# Instância singleton (criada preguiçosamente)
_instancia: _RateLimitRedis | None = None


def _obter_instancia() -> _RateLimitRedis:
    global _instancia
    if _instancia is None:
        _instancia = _RateLimitRedis()
    return _instancia


def verificar_rate_limit(
    tenant_id: str,
    session_id: str,
    *,
    max_operacoes: int | None = None,
    janela_segundos: int | None = None,
) -> None:
    """Verifica se a sessão excedeu o rate limit.

    Args:
        tenant_id: ID do tenant.
        session_id: ID da sessão.
        max_operacoes: máximo de operações por janela (default: settings).
        janela_segundos: tamanho da janela em segundos (default: settings).

    Raises:
        RateLimitExcedido: se o limite foi excedido.
    """
    max_op = max_operacoes or getattr(
        settings, "FERRAMENTAS_OS_RATE_LIMIT_MAX_OPERACOES", DEFAULT_MAX_OPERACOES
    )
    janela = janela_segundos or getattr(
        settings, "FERRAMENTAS_OS_RATE_LIMIT_JANELA_SEGUNDOS", DEFAULT_JANELA_SEGUNDOS
    )
    chave = f"rate_limit:ferramentas_os:{tenant_id}:{session_id}"

    if not _obter_instancia().verificar(chave, max_op, janela):
        logger.warning(
            "Rate limit excedido | tenant=%s sessao=%s max=%d janela=%ds",
            tenant_id,
            session_id,
            max_op,
            janela,
        )
        raise RateLimitExcedido(
            f"Rate limit excedido: máximo {max_op} operações por {janela}s. "
            f"Tente novamente mais tarde."
        )


def registrar_bloqueio_rate_limit(
    tenant_id: str,
    session_id: str,
    motivo: str = "rate_limit_excedido",
) -> None:
    """Registra bloqueio por rate limit em SecurityEvent (best-effort)."""
    from permissoes.models import SecurityEvent

    try:
        SecurityEvent.objects.create(
            session_id=session_id,
            event_type="comando_negado",
            action=f"rate_limit:{motivo}",
            reason=(f"Rate limit excedido para tenant {tenant_id} (sessão {session_id})")[:500],
            severity="HIGH",
        )
    except Exception:  # noqa: BLE001
        # Auditoria best-effort: o bloqueio já aconteceu, não derruba por isso.
        logger.exception("Falha ao gravar SecurityEvent de rate limit")
