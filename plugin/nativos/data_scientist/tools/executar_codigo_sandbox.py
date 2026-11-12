# TRACE: 008-alta-coesao-baixo-acoplamento | Tool: executar_codigo_sandbox — executa Python no sandbox do runtime (T136). | sha256:ce51292e
"""Tool: executar_codigo_sandbox — executa Python no sandbox do runtime (T136).

Delegação ao gateway único ``permissoes.sandbox``: sem provedor disponível o
resultado é ``sucesso=False`` — o código **nunca** roda no processo principal
(fallback local removido). O workspace do tenant (raiz T135) é montado em
``/sandbox`` quando o contexto da sessão estiver disponível.
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)

TIMEOUT_SEGUNDOS = 60


def executar_codigo_sandbox(
    codigo: str,
    dependencias: list[str] | None = None,
    **kwargs: Any,
) -> dict[str, Any]:
    """Executa código Python em contêiner efêmero isolado (rede: none).

    Args:
        codigo: Código Python a executar.
        dependencias: Pacotes pip extras (ex.: ["pandas", "matplotlib"]).
        **kwargs: ``ctx`` da sessão (ToolBus) — usado p/ montar o workspace.

    Returns:
        Dict com ``sucesso``, ``stdout``, ``stderr``, ``retorno`` e
        ``provider``; provedor indisponível vira ``provider="nenhum"``
        com ``erro`` (fail-closed, nada executado).
    """
    from permissoes.sandbox import SandboxIndisponivel, obter_sandbox

    try:
        sandbox = obter_sandbox()
        return sandbox.executar_codigo(
            codigo,
            dependencias=dependencias,
            timeout=TIMEOUT_SEGUNDOS,
            workspace=_workspace_do_ctx(kwargs.get("ctx") or {}),
        )
    except SandboxIndisponivel as exc:
        logger.warning("Sandbox indisponível — código não executado: %s", exc)
        return {
            "sucesso": False,
            "stdout": "",
            "stderr": "",
            "retorno": -1,
            "provider": "nenhum",
            "erro": f"Sandbox indisponível: {exc}",
        }


def _workspace_do_ctx(ctx: dict) -> str | None:
    """Raiz do tenant/department (T135) se existir no disco."""
    tenant_id = ctx.get("tenant_id")
    if not tenant_id:
        return None
    from ferramentas.caminhos import raiz_sandbox

    raiz = raiz_sandbox(tenant_id, ctx.get("department_id"))
    return str(raiz) if raiz.is_dir() else None
