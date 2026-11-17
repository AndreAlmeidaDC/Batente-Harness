# TRACE: 008-alta-coesao-baixo-acoplamento | DecidirReflexivoNode: Roteamento condicional para o blueprint reflexivo. | sha256:ea02d934
# TRACE: 008-alta-coesao-baixo-acoplamento | `DecidirReflexivoNode` — roteamento para ReAct + reflexão | sha256:placeholder
"""DecidirReflexivoNode: Roteamento condicional para o blueprint reflexivo.

Estende o roteamento do DecidirNode: quando a última mensagem é uma
resposta final (sem tool_calls) e o modo reflexivo está ativo, roteia para
o nó de reflexão antes de encerrar.
"""

from __future__ import annotations

from typing import Any

from langchain_core.messages import AIMessage
from langgraph.graph import END

from agente_runtime.grafo.nodes.base import BaseNode
from agente_runtime.grafo.nodes.decidir_node import DecidirNode
from agente_runtime.grafo.react_loop_helpers import EstadoReact


class DecidirReflexivoNode(DecidirNode):
    """Roteamento que insere o nó de reflexão antes de encerrar."""

    def __call__(self, estado: EstadoReact) -> str:
        ultima = estado["messages"][-1]
        tem_tools = bool(getattr(ultima, "tool_calls", None))

        if tem_tools and estado["current_turn"] < estado["max_turns"]:
            return "gate"
        if tem_tools:
            return "limite"

        # Sem tool_calls: resposta final do assistente.
        if estado.get("modo_reflexivo", False):
            # Vai para reflexão: o ReflexaoNode decide se encerra ou corrige.
            return "reflexao"

        return END
