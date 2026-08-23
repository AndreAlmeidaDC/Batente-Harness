"""Filtro de saída (egress) da sandbox.

Controla quais domínios a sandbox pode acessar na internet. Conexões
para domínios fora da allowlist são bloqueadas e registradas em
SecurityEvent como violação de egress.
"""

import logging

from django.conf import settings

from permissoes.models import SecurityEvent

logger = logging.getLogger(__name__)

DOMINIOS_DEFAULT = [
    "api.openai.com",
    "api.anthropic.com",
    "api.deepseek.com",
    "pypi.org",
    "files.pythonhosted.org",
]


def dominios_permitidos():
    """Retorna a allowlist de domínios configurada."""
    return list(getattr(settings, "EGRESS_ALLOWED_DOMAINS", DOMINIOS_DEFAULT))


class SaidaBloqueada(Exception):
    """Conexão de saída bloqueada pelo filtro."""


class FiltroDeSaida:
    """Valida domínios de saída contra a allowlist."""

    def __init__(self, dominios=None):
        self.dominios = set(dominios or dominios_permitidos())

    def _normalizar(self, host):
        return host.lower().rstrip(".")

    def permitido(self, host):
        """Retorna True se o host está na allowlist (exato ou subdomínio)."""
        host = self._normalizar(host)
        for dominio in self.dominios:
            dominio = self._normalizar(dominio)
            if host == dominio or host.endswith("." + dominio):
                return True
        return False

    def validar(self, url, session_id=None):
        """Bloqueia a URL se o host não estiver na allowlist."""
        from urllib.parse import urlparse

        host = urlparse(url).hostname
        if not host:
            raise SaidaBloqueada(f"URL sem host válido: {url}")
        if not self.permitido(host):
            SecurityEvent.objects.create(
                session_id=session_id,
                event_type="egress_negado",
                action=url,
                reason=f"domínio '{host}' fora da allowlist de saída",
                severity="HIGH",
            )
            logger.warning("Egress bloqueado para %s", host)
            raise SaidaBloqueada(f"Domínio '{host}' não está na allowlist de saída.")
        return True