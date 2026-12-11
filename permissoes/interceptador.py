# TRACE: 008-alta-coesao-baixo-acoplamento | Interceptador de permissões do zero-trust. | sha256:7002eb95
# TRACE: 019 | Interceptador — delega para permissoes.execucao. | sha256:pendente
"""Interceptador de permissões do zero-trust.

Valida comandos e caminhos antes da execução na sandbox, delegando a
validação de execução para o núcleo unificado em ``permissoes.executar``.

Mantém a interface pública para compatibilidade com chamadores existentes.
"""

from __future__ import annotations

import logging
from pathlib import PurePosixPath

from permissoes.execucao import RAIZ_SANDBOX, validar_execucao
from permissoes.models import SecurityEvent

logger = logging.getLogger(__name__)


class PermissaoNegada(Exception):
    """Permissão negada pelo interceptador."""


def _auditar(
    event_type: str,
    action: str,
    reason: str,
    severity: str,
    session_id=None,
) -> None:
    """Registra a violação em ``SecurityEvent`` (best-effort) e em log."""
    try:
        SecurityEvent.objects.create(
            session_id=session_id,
            event_type=event_type,
            action=str(action)[:255],
            reason=reason[:500],
            severity=severity,
        )
    except Exception:  # noqa: BLE001
        logger.exception("[interceptador] falha ao gravar SecurityEvent | %s", action)


class InterceptadorDePermissoes:
    """Valida comandos e caminhos antes da execução na sandbox."""

    @staticmethod
    def validar_comando(comando, session_id=None):
        """Bloqueia comandos fora da allowlist de intenção.

        Aceita uma string de comando, divide em argv e delega para
        ``permissoes.executar.validar_execucao``.
        """
        if not comando or not comando.strip():
            _auditar(
                "comando_negado",
                comando,
                "comando vazio",
                "HIGH",
                session_id,
            )
            raise PermissaoNegada("Comando vazio.")

        argv = comando.split()
        validar_execucao(argv, session_id=session_id)
        return True

    @staticmethod
    def validar_caminho(caminho, session_id=None):
        """Bloqueia path traversal: qualquer segmento ``..`` nega."""
        if not isinstance(caminho, str):
            raise PermissaoNegada("Caminho inválido.")

        try:
            resolvido = _normalizar_caminho(caminho)
        except PermissaoNegada:
            _auditar(
                "path_traversal",
                caminho,
                f"caminho fora da raiz da sandbox: {caminho}",
                "CRITICAL",
                session_id,
            )
            raise

        if not resolvido.is_relative_to(RAIZ_SANDBOX):
            _auditar(
                "path_traversal",
                caminho,
                f"caminho fora da raiz da sandbox: {resolvido}",
                "CRITICAL",
                session_id,
            )
            raise PermissaoNegada(f"Caminho fora da sandbox: {caminho}")
        return resolvido


def _normalizar_caminho(caminho: str) -> PurePosixPath:
    """Normaliza um caminho POSIX com fail-closed para segmento '..'."""
    partes = []
    for parte in str(caminho).replace("\\", "/").split("/"):
        if parte in ("", "."):
            continue
        if parte == "..":
            raise PermissaoNegada(f"Caminho contém segmento '..': {caminho}")
        partes.append(parte)
    return PurePosixPath("/" + "/".join(partes))
