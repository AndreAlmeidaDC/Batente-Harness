# TRACE: 008-alta-coesao-baixo-acoplamento | Node pós-gate: continua ou encerra | sha256:f6a7b8c9
"""AposGateNode: Após gate, vai para ferramenta se aprovado, senão END."""

from __future__ import annotations

from langgraph.graph import END

from agente_runtime.grafo.nodes.base import BaseNode
from agente_runtime.grafo.react_loop_helpers import EstadoReact


class AposGateNode(BaseNode):
    """Node que decide após gate: ferramenta se aprovado, END se rejeitado."""

    def __call__(self, estado: EstadoReact) -> str:
        decisao = estado.get("aprovacao") or {}
        if decisao and not decisao.get("aprovado"):
            return END
        return "ferramenta"