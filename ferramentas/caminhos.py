# TRACE: 008-alta-coesao-baixo-acoplamento | Resolução de caminhos de arquivo escopada por tenant/department (T135). | sha256:7eb65401
"""Resolução de caminhos de arquivo escopada por tenant/department (T135).

Toda tool de I/O do ToolBus resolve ``caminho``/``entrada``/``saida`` contra
a sandbox ``BASE_DIR/data/sandbox/<tenant>/<department>/``. Caminho relativo
é ancorado na raiz; absoluto só vale se já estiver dentro dela; ``..`` e
symlinks que escapam viram :class:`CaminhoBloqueado` com
``SecurityEvent(event_type="path_traversal")`` (best-effort, mesmo padrão de
``permissoes/mcp_stdio.py``).

Rationale: sem um helper único, só ``file_skill_office`` validava caminho —
``ler_pdf``/``gerar_excel`` liam e gravavam qualquer caminho que o LLM
escrevesse (leitura/escrita arbitrária via prompt injection). O decorator
:func:`com_caminhos` aplica a regra no bind das tools sem repetir
try/except em 14 funções (um módulo, um mecanismo, por conceito).
"""

from __future__ import annotations

import functools
import inspect
import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

__all__ = ["CaminhoBloqueado", "com_caminhos", "raiz_sandbox", "resolver_caminho"]


class CaminhoBloqueado(Exception):
    """Caminho fora da sandbox do tenant/department (traversal ou absoluto alheio)."""


def raiz_sandbox(tenant_id: object, department_id: object = None) -> Path:
    """Raiz de arquivos do escopo (``data/sandbox/<tenant>/<department>``).

    Args:
        tenant_id: id do tenant; ausente vira ``anon``.
        department_id: id do department (opcional) — subdiretório da raiz.

    Returns:
        Caminho absoluto (ainda não criado em disco).
    """
    from django.conf import settings

    raiz = Path(settings.BASE_DIR) / "data" / "sandbox" / str(tenant_id or "anon")
    if department_id:
        raiz = raiz / str(department_id)
    return raiz


def _auditar_bloqueio(caminho: str) -> None:
    """Registra a tentativa em ``SecurityEvent`` (best-effort) e em log."""
    logger.warning("[caminhos] caminho bloqueado | %s", caminho)
    from permissoes.models import SecurityEvent

    try:
        SecurityEvent.objects.create(
            event_type="path_traversal",
            action=str(caminho)[:255],
            reason=f"fora da sandbox do tenant: {caminho}"[:500],
            severity="HIGH",
        )
    except Exception:
        # Auditoria best-effort: o bloqueio precisa acontecer mesmo com o
        # banco indisponível (falha logada, nunca silenciosa).
        logger.exception("[caminhos] falha ao gravar SecurityEvent | %s", caminho)


def resolver_caminho(caminho: str, contexto: dict | None = None) -> Path:
    """Resolve um caminho de tool dentro da sandbox do tenant/department.

    Args:
        caminho: valor vindo do LLM (relativo à sandbox ou absoluto dentro dela).
        contexto: ctx da tool (``tenant_id``/``department_id``).

    Returns:
        Caminho absoluto validado, com os pais criados (tools de escrita
        exigem diretório existente; criar pasta em leitura é inofensivo).

    Raises:
        CaminhoBloqueado: caminho vazio, com traversal ou absoluto fora da raiz.
    """
    if not isinstance(caminho, str) or not caminho.strip():
        raise CaminhoBloqueado("Caminho vazio.")
    contexto = contexto or {}
    raiz = raiz_sandbox(contexto.get("tenant_id"), contexto.get("department_id")).resolve()
    bruto = Path(caminho.strip())
    alvo = (bruto if bruto.is_absolute() else raiz / bruto).resolve()
    if not alvo.is_relative_to(raiz):
        _auditar_bloqueio(caminho)
        raise CaminhoBloqueado(f"Caminho fora da sandbox permitida: {caminho}")
    alvo.parent.mkdir(parents=True, exist_ok=True)
    return alvo


def com_caminhos(*nomes: str) -> Callable:
    """Decorator de tool: resolve parâmetros de caminho na sandbox antes de rodar.

    Uso (sempre ABAIXO de ``@registrar_tool``, que o embrulha por último)::

        @registrar_tool(...)
        @com_caminhos("caminho")
        def ler_pdf(caminho, ..., ctx=None): ...

    Itens de ``list[str]`` (ex.: ``juntar_pdfs``) são resolvidos um a um e
    valores padrão entram via ``apply_defaults`` (ex.: ``criar_grafico``).
    Caminho bloqueado vira ``{"erro": ...}`` sem invocar a função original.

    Args:
        nomes: parâmetros da tool que são caminhos de arquivo.

    Returns:
        Decorator que preserva nome e assinatura da função original.
    """

    def decorador(funcao: Callable) -> Callable:
        assinatura = inspect.signature(funcao)

        @functools.wraps(funcao)
        def interna(*args: Any, **kwargs: Any) -> Any:
            vinculo = assinatura.bind(*args, **kwargs)
            vinculo.apply_defaults()
            contexto = vinculo.arguments.get("ctx") or {}
            for nome in nomes:
                valor = vinculo.arguments.get(nome)
                if valor is None:
                    continue
                try:
                    if isinstance(valor, (list, tuple)):
                        vinculo.arguments[nome] = [
                            str(resolver_caminho(str(item), contexto)) for item in valor
                        ]
                    else:
                        vinculo.arguments[nome] = str(resolver_caminho(str(valor), contexto))
                except CaminhoBloqueado as exc:
                    return {"erro": str(exc)}
            return funcao(*vinculo.args, **vinculo.kwargs)

        return interna

    return decorador
