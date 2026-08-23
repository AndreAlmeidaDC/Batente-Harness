"""Interceptador de permissões do zero-trust.

Valida comandos contra uma allowlist determinística e caminhos de
arquivo contra path traversal, registrando toda violação em
SecurityEvent.
"""

import logging
import posixpath
from pathlib import PurePosixPath

from permissoes.models import SecurityEvent

logger = logging.getLogger(__name__)

ALLOWLIST_COMANDOS = {"pytest", "ruff", "git", "python", "mkdir", "cp"}

RAIZ_SANDBOX = PurePosixPath("/sandbox")


def _normalizar(caminho):
    """Normaliza o caminho POSIX manualmente (sem resolve)."""
    partes = []
    for parte in str(caminho).replace("\\", "/").split("/"):
        if parte in ("", "."):
            continue
        if parte == "..":
            if partes:
                partes.pop()
            else:
                return RAIZ_SANDBOX
        else:
            partes.append(parte)
    return PurePosixPath("/" + "/".join(partes))


class PermissaoNegada(Exception):
    """Permissão negada pelo interceptador."""


class InterceptadorDePermissoes:
    """Valida comandos e caminhos antes da execução na sandbox."""

    @staticmethod
    def validar_comando(comando, session_id=None):
        """Bloqueia comandos fora da allowlist."""
        partes = comando.split()
        if not partes:
            raise PermissaoNegada("Comando vazio.")
        if partes[0] not in ALLOWLIST_COMANDOS:
            SecurityEvent.objects.create(
                session_id=session_id,
                event_type="comando_negado",
                action=comando,
                reason=f"comando '{partes[0]}' fora da allowlist",
                severity="HIGH",
            )
            raise PermissaoNegada(f"Comando '{partes[0]}' não está na allowlist.")
        return True

    @staticmethod
    def validar_caminho(caminho, session_id=None):
        """Bloqueia path traversal normalizando e comparando com a raiz."""
        if not isinstance(caminho, str):
            raise PermissaoNegada("Caminho inválido.")
        resolvido = _normalizar(caminho)
        if not resolvido.is_relative_to(RAIZ_SANDBOX):
            SecurityEvent.objects.create(
                session_id=session_id,
                event_type="path_traversal",
                action=caminho,
                reason=f"caminho fora da raiz da sandbox: {resolvido}",
                severity="CRITICAL",
            )
            raise PermissaoNegada(f"Caminho fora da sandbox: {caminho}")
        return resolvido