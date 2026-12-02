# TRACE: 008-alta-coesao-baixo-acoplamento | Grafo linear legado (polling-based) | sha256:b0131d99
"""Construção de grafos LangGraph do agente.

O `react_loop` (default) implementa o loop Perceber → Planejar → Agir →
Observar com aprovação humana nativa via `interrupt()`: ao solicitar uma
ação mutável, o grafo suspende e o estado é persistido no checkpointer;
a retomada acontece por `thread_id` com `Command(resume=...)`, sem polling.
"""

from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt


class EstadoSessao(TypedDict):
    """Estado persistido do grafo."""

    session_id: str
    tenant_id: str
    department_id: str | None
    employee_id: str
    messages: list
    current_turn: int
    max_turns: int
    accumulated_cost: float
    status: str
    pending_approval: bool
    aprovacao: dict | None


def construir_grafo(nodes, checkpointer=None):
    """Monta o grafo `react_loop` com os nós fornecidos pelo runtime.

    `nodes` deve conter `perceber`, `planejar`, `agir` e `observar`, cada
    um uma função que recebe o estado e devolve um dict de atualização
    parcial. O `agir` pode chamar `interrupt()` para pausar em aprovação.
    """
    builder = StateGraph(EstadoSessao)

    builder.add_node("perceber", nodes["perceber"])
    builder.add_node("planejar", nodes["planejar"])
    builder.add_node("agir", nodes["agir"])
    builder.add_node("observar", nodes["observar"])

    builder.add_edge(START, "perceber")
    builder.add_edge("perceber", "planejar")
    builder.add_edge("planejar", "agir")
    builder.add_edge("agir", "observar")

    def decidir_continuar(estado):
        if estado.get("status") in ("COMPLETED", "FAILED"):
            return END
        if estado.get("pending_approval"):
            return END
        if estado.get("current_turn", 0) >= estado.get("max_turns", 15):
            return END
        return "perceber"

    builder.add_conditional_edges(
        "observar",
        decidir_continuar,
        {"perceber": "perceber", END: END},
    )

    return builder.compile(checkpointer=checkpointer)


def solicitar_aprovacao(estado, descricao: str):
    """Suspende o grafo para aprovação humana e devolve a decisão ao retomar.

    A função retorna o valor de `Command(resume=...)` quando o grafo é
    retomado pelo mesmo `thread_id`.
    """
    return interrupt(
        {
            "tipo": "aprovacao",
            "session_id": estado["session_id"],
            "turn": estado["current_turn"],
            "descricao": descricao,
        }
    )
