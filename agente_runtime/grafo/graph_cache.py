# TRACE: 008-alta-coesao-baixo-acoplamento | `GraphCache` — fingerprint → CompiledGraph | sha256:38dca024
"""GraphCache: Cache de grafo compilado por fingerprint de tools + model_builder.

Evita recompilação do StateGraph a cada sessão.
"""

from __future__ import annotations

import hashlib
from typing import Any, Callable

from langchain_core.tools import StructuredTool
from langgraph.graph import END, StateGraph

from agente_runtime.grafo.react_loop_helpers import EstadoReact
from agente_runtime.grafo.nodes import (
    AgenteNode,
    GateNode,
    FerramentaNode,
    DecidirNode,
    DecidirReflexivoNode,
    AposGateNode,
    LimiteNode,
    ReflexaoNode,
)
from agente_runtime.grafo.checkpointer import obter_checkpointer


class GraphCache:
    """Cache de grafos compilados indexado por fingerprint de tools + model_builder.

    Evita recompilação do StateGraph a cada sessão.
    """

    _grafo_cache: dict[str, tuple[Any, Any]] = {}  # fingerprint -> (CompiledGraph, weakref)

    @classmethod
    def _fingerprint(
        cls,
        tools: list[StructuredTool],
        model_builder: Callable | None,
        blueprint: str = "react_loop",
    ) -> str:
        """Gera fingerprint determinístico baseado nos nomes das tools + model_builder + blueprint."""
        nomes = sorted(t.name for t in tools)
        tools_part = "|".join(nomes)
        builder_id = id(model_builder) if model_builder else "default"
        return hashlib.md5(f"{tools_part}::{builder_id}::{blueprint}".encode()).hexdigest()[:16]

    @classmethod
    def get_or_build(
        cls,
        tools: list[StructuredTool],
        runtime_ref,
        model_builder: Callable | None = None,
        blueprint: str = "react_loop",
    ) -> Any:
        """Retorna grafo compilado do cache ou cria novo.

        Armazena o weakref junto com o grafo para detectar se o runtime ainda está vivo.
        """
        fingerprint = cls._fingerprint(tools, model_builder, blueprint)

        if fingerprint in cls._grafo_cache:
            cached_grafo, cached_ref = cls._grafo_cache[fingerprint]
            # Verifica se o weakref ainda está vivo (runtime não foi coletado)
            if cached_ref() is not None:
                return cached_grafo
            # Runtime morto - invalida entrada
            cls._grafo_cache.pop(fingerprint, None)

        grafo = cls._construir_grafo(tools, runtime_ref, blueprint=blueprint)
        cls._grafo_cache[fingerprint] = (grafo, runtime_ref)
        return grafo

    @classmethod
    def _construir_grafo(
        cls, tools: list[StructuredTool], runtime_ref, blueprint: str = "react_loop"
    ) -> Any:
        """Constrói o StateGraph com nodes class-based.

        Para ``blueprint="react_reflexivo"`` insere o nó de reflexão antes
        de encerrar, permitindo auto-avaliação e correção da resposta final.
        """

        # Instancia nodes (reutilizáveis graças a __slots__ + weakref)
        agente_node = AgenteNode(tools, runtime_ref)
        gate_node = GateNode(tools, runtime_ref)
        ferramenta_node = FerramentaNode(tools, runtime_ref)
        apos_gate_node = AposGateNode(tools, runtime_ref)
        limite_node = LimiteNode(tools, runtime_ref)

        if blueprint == "react_reflexivo":
            decidir_node = DecidirReflexivoNode(tools, runtime_ref)
            reflexao_node = ReflexaoNode(tools, runtime_ref)

            builder = StateGraph(EstadoReact)
            builder.add_node("agente", agente_node)
            builder.add_node("gate", gate_node)
            builder.add_node("ferramenta", ferramenta_node)
            builder.add_node("reflexao", reflexao_node)
            builder.add_node("limite", limite_node)

            builder.add_edge("__start__", "agente")
            builder.add_conditional_edges(
                "agente",
                decidir_node,
                {"gate": "gate", "limite": "limite", "reflexao": "reflexao", "__end__": END},
            )
            builder.add_conditional_edges(
                "gate", apos_gate_node, {"ferramenta": "ferramenta", "__end__": END}
            )
            # Após reflexão: volta ao agente para correção, ou encerra.
            builder.add_conditional_edges(
                "reflexao",
                lambda estado: "agente" if estado.get("status") == "RUNNING" else END,
                {"agente": "agente", "__end__": END},
            )
            builder.add_edge("ferramenta", "agente")
            builder.add_edge("limite", END)
        else:
            decidir_node = DecidirNode(tools, runtime_ref)

            builder = StateGraph(EstadoReact)
            builder.add_node("agente", agente_node)
            builder.add_node("gate", gate_node)
            builder.add_node("ferramenta", ferramenta_node)
            builder.add_node("limite", limite_node)

            builder.add_edge("__start__", "agente")
            builder.add_conditional_edges(
                "agente",
                decidir_node,
                {"gate": "gate", "limite": "limite", "__end__": END},
            )
            builder.add_conditional_edges(
                "gate", apos_gate_node, {"ferramenta": "ferramenta", "__end__": END}
            )
            builder.add_edge("ferramenta", "agente")
            builder.add_edge("limite", END)

        return builder.compile(checkpointer=obter_checkpointer())

    @classmethod
    def invalidate(cls, fingerprint: str | None = None) -> None:
        """Invalida cache (útil em testes ou deploy)."""
        if fingerprint:
            cls._grafo_cache.pop(fingerprint, None)
        else:
            cls._grafo_cache.clear()
