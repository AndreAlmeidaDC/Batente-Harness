# TRACE: 008-alta-coesao-baixo-acoplamento | Limite de tentativas por IP (login e registro) — item 23 da auditoria 2.0. | sha256:ca12a4d9
"""Limite de tentativas por IP (login e registro) — item 23 da auditoria 2.0.

Contador em ``django.core.cache`` (LocMem no padrão; Redis se configurado) —
sem dependência externa. Política: 5 tentativas a cada 5 minutos por IP e
namespace; o sucesso zera a contagem. Falha de cache nunca derruba a
autenticação: o helper é best-effort e registra em log.
"""

from __future__ import annotations

import logging

from django.core.cache import cache
from django.http import HttpRequest

logger = logging.getLogger(__name__)

#: (namespace) -> (máximo de tentativas, janela em segundos)
LIMITES: dict[str, tuple[int, int]] = {
    "login": (5, 300),
    "registro": (5, 300),
}


def ip_do_request(request: HttpRequest) -> str:
    """IP do cliente para a chave do throttle (REMOTE_ADDR; proxy via XFF)."""
    xff = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if xff:
        return xff.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "desconhecido")


def _chave(namespace: str, ip: str) -> str:
    return f"throttle:{namespace}:{ip}"


def tentativa_permitida(namespace: str, ip: str) -> bool:
    """Registra uma tentativa e diz se ela cabe no limite do namespace.

    Args:
        namespace: identificador da política (``login``/``registro``).
        ip: endereço do cliente.

    Returns:
        ``True`` se a tentativa está dentro do limite; ``False`` se estourou
        (nada além do contador muda — o chamador deve responder 429).
    """
    max_tentativas, janela = LIMITES.get(namespace, (5, 300))
    chave = _chave(namespace, ip)
    try:
        cache.add(chave, 0, timeout=janela)
        total = cache.incr(chave)
    except Exception:
        logger.exception("throttle indisponivel | namespace=%s | ip=%s", namespace, ip)
        return True  # fail-open: indisponibilidade de cache não bloqueia login
    if total > max_tentativas:
        logger.warning("throttle estourado | namespace=%s | ip=%s | total=%s", namespace, ip, total)
        return False
    return True


def limpar_tentativas(namespace: str, ip: str) -> None:
    """Zera o contador (sucesso legítimo)."""
    try:
        cache.delete(_chave(namespace, ip))
    except Exception:
        logger.exception("throttle: falha ao limpar | namespace=%s | ip=%s", namespace, ip)
