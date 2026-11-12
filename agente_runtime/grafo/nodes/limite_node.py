# TRACE: 008-alta-coesao-baixo-acoplamento | LimiteNode: fecha a sessão quando max_turns estoura com tool_calls pendentes (T127). | sha256:efd5e77d
"""LimiteNode: fecha a sessão quando max_turns estoura com tool_calls pendentes (T127)."""

from __future__ import annotations

from typing import Any

from langchain_core.messages import AIMessage

from agente_runtime.grafo.nodes.base import BaseNode
from agente_runtime.grafo.react_loop_helpers import (
    EstadoReact,
    _adicionar_step,
    _registrar_io_por_id,
    _salvar_live_status,
)


class LimiteNode(BaseNode):
    """Substitui a última AIMessage com tool_calls por resposta final de limite.

    Garante que a sessão termine em ``COMPLETED`` com mensagem visível ao
    usuário e ``tool_calls`` zerados (nunca reconstroi chamada órfã em T160).
    """

    def __call__(self, estado: EstadoReact) -> dict[str, Any]:
        ultima = estado["messages"][-1]
        max_turns = estado.get("max_turns", 15)
        motivo = f"Limite de {max_turns} turnos atingido; chamadas de ferramenta não executadas."
        revisada = AIMessage(content=motivo, tool_calls=[], id=ultima.id)

        live = estado.setdefault("live_status", {"phase": "idle", "steps": []})
        _adicionar_step(
            live,
            "limite_turnos",
            motivo,
            phase="limite_turnos",
            result="max_turns",
            current_turn=estado.get("current_turn"),
            max_turns=max_turns,
        )
        _salvar_live_status(estado["session_id"], live)
        _registrar_io_por_id(
            estado,
            "gate_output",
            motivo,
            metadata={"motivo": "max_turns", "turns": estado.get("current_turn")},
        )

        return {
            "messages": [revisada],
            "status": "COMPLETED",
            "aprovacao": None,
            "terminal_motivo": f"limite de {max_turns} turnos atingido",
        }
