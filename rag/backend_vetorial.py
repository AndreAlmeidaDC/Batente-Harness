# TRACE: 008-alta-coesao-baixo-acoplamento | item 5 seletor backend vetorial | sha256:9c75b9a1
"""Seletor de backend vetorial (item 5 da auditoria 2.0).

Escolhe entre o backend **pgvector** (PostgreSQL) e o **ChromaDB**
(desenvolvimento/SQLite) pelo motor em ``DATABASES`` ou pelo ajuste
explícito ``RAG_BACKEND_VETORIAL``, com import **lazy**: o modo SQLite nunca
importa ``psycopg``/``pgvector``.

A superfície comum fica no Protocol ``BaseVetorial`` — todo backend precisa
expor as mesmas funções nomeadas; o seletor valida o contrato no
carregamento (fail fast) e delega por facade com as mesmas assinaturas que
os consumidores (``pipeline``, ``recuperador``, ``amostragem``) já usam.
"""

from __future__ import annotations

import importlib
from typing import Protocol, runtime_checkable

from django.conf import settings

#: nome lógico → módulo de implementação (import lazy).
MODULOS: dict[str, str] = {
    "pgvector": "rag.base_vetorial_pgvector",
    "chroma": "rag.base_vetorial",
}

#: Funções que todo backend precisa expor (contrato validado no carregamento).
MEMBROS: tuple[str, ...] = (
    "inserir_chunks",
    "consultar_vetores",
    "consultar_vetores_escopos",
    "apagar_por_escopo",
    "apagar_por_departamento",
    "listar_chunks_departamento",
    "obter_cliente",
    "obter_colecao",
)


@runtime_checkable
class BaseVetorial(Protocol):
    """Contrato comum de qualquer backend vetorial do RAG.

    As implementações são módulos cujas funções usam argumentos keyword-only
    (sem ``self``) — o Protocol documenta a superfície e habilita o check
    estrutural com ``isinstance``.
    """

    def inserir_chunks(*args, **kwargs) -> list[str]: ...
    def consultar_vetores(*args, **kwargs) -> list[dict]: ...
    def consultar_vetores_escopos(*args, **kwargs) -> list[dict]: ...
    def apagar_por_escopo(*args, **kwargs) -> int: ...
    def apagar_por_departamento(*args, **kwargs) -> int: ...
    def listar_chunks_departamento(*args, **kwargs) -> list[dict]: ...
    def obter_cliente(*args, **kwargs): ...
    def obter_colecao(*args, **kwargs): ...


def escolher_backend() -> str:
    """Resolve o backend lógico: ajuste explícito vence o motor do banco.

    Returns:
        ``"pgvector"`` ou ``"chroma"``.

    Raises:
        ValueError: se ``RAG_BACKEND_VETORIAL`` tiver valor desconhecido
            (falha alto, sem cair silenciosamente no backend errado).
    """
    ajuste = str(getattr(settings, "RAG_BACKEND_VETORIAL", "") or "").strip().lower()
    if ajuste in MODULOS:
        return ajuste
    if ajuste:
        raise ValueError(
            f"RAG_BACKEND_VETORIAL desconhecido: {ajuste!r} "
            f"(valores aceitos: {', '.join(sorted(MODULOS))})"
        )
    engine = str((settings.DATABASES or {}).get("default", {}).get("ENGINE", ""))
    return "pgvector" if "postgresql" in engine else "chroma"


_modulos: dict[str, object] = {}


def obter_backend() -> BaseVetorial:
    """Retorna o módulo do backend escolhido (cache por nome, import lazy).

    Raises:
        TypeError: se o módulo não implementar o contrato ``BaseVetorial``.
    """
    nome = escolher_backend()
    modulo = _modulos.get(nome)
    if modulo is None:
        modulo = importlib.import_module(MODULOS[nome])
        faltantes = [m for m in MEMBROS if not callable(getattr(modulo, m, None))]
        if faltantes:
            raise TypeError(
                f"Backend vetorial {nome!r} não implementa BaseVetorial: faltam {faltantes}"
            )
        if not isinstance(modulo, BaseVetorial):
            raise TypeError(f"Backend vetorial {nome!r} não satisfaz o Protocol BaseVetorial")
        _modulos[nome] = modulo
    return modulo


def inserir_chunks(
    *,
    tenant_id: str,
    department_id: str | None = None,
    escopo: str = "departamento",
    agent_template_id: str | None = None,
    chunks: list[dict],
    tenant=None,
) -> list[str]:
    """Insere chunks no backend escolhido (ver ``BaseVetorial.inserir_chunks``)."""
    return obter_backend().inserir_chunks(
        tenant_id=tenant_id,
        department_id=department_id,
        escopo=escopo,
        agent_template_id=agent_template_id,
        chunks=chunks,
        tenant=tenant,
    )


def consultar_vetores(
    *,
    tenant_id: str,
    department_id: str,
    consulta: str,
    top_k: int = 20,
) -> list[dict]:
    """Busca top-k por departamento no backend escolhido."""
    return obter_backend().consultar_vetores(
        tenant_id=tenant_id,
        department_id=department_id,
        consulta=consulta,
        top_k=top_k,
    )


def consultar_vetores_escopos(
    *,
    tenant_id: str,
    consulta: str,
    top_k: int = 20,
    camadas: list[dict] | None = None,
) -> list[dict]:
    """Busca top-k em união de camadas no backend escolhido."""
    return obter_backend().consultar_vetores_escopos(
        tenant_id=tenant_id,
        consulta=consulta,
        top_k=top_k,
        camadas=camadas,
    )


def apagar_por_escopo(
    *,
    tenant_id: str,
    escopo: str,
    department_id: str | None = None,
    agent_template_id: str | None = None,
) -> int:
    """Apaga chunks de uma camada no backend escolhido."""
    return obter_backend().apagar_por_escopo(
        tenant_id=tenant_id,
        escopo=escopo,
        department_id=department_id,
        agent_template_id=agent_template_id,
    )


def apagar_por_departamento(*, tenant_id: str, department_id: str) -> int:
    """Apaga a camada de departamento no backend escolhido."""
    return obter_backend().apagar_por_departamento(tenant_id=tenant_id, department_id=department_id)


def listar_chunks_departamento(*, tenant_id: str, department_id: str) -> list[dict]:
    """Lista chunks do departamento (amostragem/schema) no backend escolhido."""
    return obter_backend().listar_chunks_departamento(
        tenant_id=tenant_id, department_id=department_id
    )


def obter_cliente():
    """Cliente/conexão do backend escolhido (uso avançado; prefira as facades)."""
    return obter_backend().obter_cliente()


def obter_colecao():
    """Coleção/tabela do backend escolhido (uso avançado; prefira as facades)."""
    return obter_backend().obter_colecao()
