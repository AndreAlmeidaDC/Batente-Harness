# TRACE: 008-alta-coesao-baixo-acoplamento | `DecidirNode` — roteamento puro stateless | sha256:a5878eb7
"""DecidirNode: Roteamento condicional puro (stateless)."""

from __future__ import annotations

from typing import Any

from langchain_core.messages import AIMessage
from langgraph.graph import END

from agente_runtime.grafo.nodes.base import BaseNode
from agente_runtime.grafo.react_loop_helpers import EstadoReact


class DecidirNode(BaseNode):
    """Node stateless que decide rota: 'gate', 'limite' ou END (T127)."""

    def __call__(self, estado: EstadoReact) -> str:
        ultima = estado["messages"][-1]
        tem_tools = bool(getattr(ultima, "tool_calls", None))
        if tem_tools and estado["current_turn"] < estado["max_turns"]:
            return "gate"
        if tem_tools:
            # T127: limite estourado com tool_calls pendentes → fecha no node
            return "limite"
        # Sem tool_calls: resposta final do assistente.
        # ReAct + Reflexao: quando o modo reflexivo esta ativo, roteia para
        # auto-avaliacao antes de encerrar (T116-T121).
        if estado.get("modo_reflexivo", False):
            return "reflexao"
        return END
