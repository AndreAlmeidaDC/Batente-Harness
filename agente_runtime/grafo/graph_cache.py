# TRACE: 008-alta-coesao-baixo-acoplamento | GraphCache: fingerprint -> CompiledGraph | sha256:a7b8c9d0
"""GraphCache: Cache de grafo compilado por fingerprint de tools.

Evita recompilação do StateGraph a cada sessão.
"""

from __future__ import annotations

import hashlib
from typing import Any

from langchain_core.tools import StructuredTool
from langgraph.graph import END, StateGraph

from agente_runtime.grafo.react_loop_helpers import EstadoReact
from agente_runtime.grafo.nodes import (
    AgenteNode,
    GateNode,
    FerramentaNode,
    DecidirNode,
    AposGateNode,
)
from agente_runtime.grafo.checkpointer import obter_checkpointer


class GraphCache:
    """Cache de grafos compilados indexado por fingerprint de tools."""

    _grafo_cache: dict[str, Any] = {}  # fingerprint -> CompiledGraph

    @classmethod
    def _tools_fingerprint(cls, tools: list[StructuredTool]) -> str:
        """Gera fingerprint determinístico baseado nos nomes das tools ordenados."""
        nomes = sorted(t.name for t in tools)
        return hashlib.md5("|".join(nomes).encode()).hexdigest()[:16]

    @classmethod
    def get_or_build(cls, tools: list[StructuredTool], runtime_ref) -> Any:
        """Retorna grafo compilado do cache ou cria novo."""
        fingerprint = cls._tools_fingerprint(tools)

        if fingerprint not in cls._grafo_cache:
            cls._grafo_cache[fingerprint] = cls._construir_grafo(tools, runtime_ref)

        return cls._grafo_cache[fingerprint]

    @classmethod
    def _construir_grafo(cls, tools: list[StructuredTool], runtime_ref) -> Any:
        """Constrói o StateGraph com nodes class-based."""

        # Instancia nodes (reutilizáveis graças a __slots__ + weakref)
        agente_node = AgenteNode(tools, runtime_ref)
        gate_node = GateNode(tools, runtime_ref)
        ferramenta_node = FerramentaNode(tools, runtime_ref)
        decidir_node = DecidirNode(tools, runtime_ref)
        apos_gate_node = AposGateNode(tools, runtime_ref)

        builder = StateGraph(EstadoReact)
        builder.add_node("agente", agente_node)
        builder.add_node("gate", gate_node)
        builder.add_node("ferramenta", ferramenta_node)

        builder.add_edge("__start__", "agente")
        builder.add_conditional_edges("agente", decidir_node, {"gate": "gate", "__end__": END})
        builder.add_conditional_edges("gate", apos_gate_node, {"ferramenta": "ferramenta", "__end__": END})
        builder.add_edge("ferramenta", "agente")

        return builder.compile(checkpointer=obter_checkpointer())

    @classmethod
    def invalidate(cls, fingerprint: str | None = None) -> None:
        """Invalida cache (útil em testes ou deploy)."""
        if fingerprint:
            cls._grafo_cache.pop(fingerprint, None)
        else:
            cls._grafo_cache.clear()