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
    """Fecha a invocação quando o orçamento de turnos da etapa estoura.

    O limite é por invocação (mensagem do usuário): ao atingir o orçamento da
    etapa a sessão fica concluída de forma resumível e o usuário pode enviar
    "continuar" para conceder novo orçamento. Só vira teto definitivo ao
    alcançar ``max_turns_total``.
    """

    def __call__(self, estado: EstadoReact) -> dict[str, Any]:
        ultima = estado["messages"][-1]
        max_turns = int(estado.get("max_turns", 15))
        teto_total = int(estado.get("max_turns_total", max_turns))
        turno = int(estado.get("current_turn", 0))
        budget = int(estado.get("budget_por_input", 15))
        pode_continuar = turno < teto_total

        if pode_continuar:
            motivo = (
                f"Orçamento desta etapa atingido ({budget} turnos). "
                "Envie 'continuar' para prosseguir de onde parei."
            )
            terminal_motivo = "pausa por limite de turnos da etapa (resumível)"
            resultado_step = "pausa_resumivel"
        else:
            motivo = (
                f"Limite total de {teto_total} turnos da sessão atingido; "
                "não é possível continuar automaticamente."
            )
            terminal_motivo = f"limite total de {teto_total} turnos atingido"
            resultado_step = "max_turns_total"

        content = getattr(ultima, "content", "") or ""
        if pode_continuar:
            aviso = (
                "\n\n---\n"
                f"⏸️ **Pausa por orçamento da etapa** ({budget} turnos usados nesta etapa). "
                "Ainda não concluí. Envie **continuar** para eu retomar de onde parei."
            )
            content = (content + aviso).strip() if content else motivo
        else:
            content = content or motivo
        revisada = AIMessage(content=content, tool_calls=[], id=ultima.id)

        live = estado.setdefault("live_status", {"phase": "idle", "steps": []})
        _adicionar_step(
            live,
            "limite_turnos",
            motivo,
            phase="limite_turnos",
            result=resultado_step,
            current_turn=turno,
            max_turns=max_turns,
            max_turns_total=teto_total,
            pode_continuar=pode_continuar,
        )
        _salvar_live_status(estado["session_id"], live)
        _registrar_io_por_id(
            estado,
            "gate_output",
            motivo,
            metadata={
                "motivo": "max_turns",
                "turns": turno,
                "pode_continuar": pode_continuar,
            },
        )

        return {
            "messages": [revisada],
            "status": "COMPLETED",
            "aprovacao": None,
            "terminal_motivo": terminal_motivo,
            "live_status": live,
        }
