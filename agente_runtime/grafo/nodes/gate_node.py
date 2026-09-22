# TRACE: 008-alta-coesao-baixo-acoplamento | Node gate: aprovação humana via interrupt | sha256:c3d4e5f6
"""GateNode: Interrompe para aprovação humana quando tool mutável é chamada."""

from __future__ import annotations

from typing import Any

from langchain_core.messages import AIMessage
from langgraph.types import Command, interrupt

from agente_runtime.grafo.nodes.base import BaseNode
from agente_runtime.grafo.react_loop_helpers import (
    EstadoReact,
    _adicionar_step,
    _salvar_live_status,
    _registrar_io_por_id,
)
from ferramentas.toolbus import FerramentaNaoEncontrada, obter_ferramenta


def _requer_aprovacao(nome: str) -> bool:
    try:
        spec = obter_ferramenta(nome)
    except FerramentaNaoEncontrada:
        return False
    return spec.requer_aprovacao


class GateNode(BaseNode):
    """Node de gate para aprovação humana de tools mutáveis."""

    def __call__(self, estado: EstadoReact) -> dict[str, Any]:
        ultima = estado["messages"][-1]
        chamadas = list(getattr(ultima, "tool_calls", None) or [])
        exigidas = [c for c in chamadas if _requer_aprovacao(c.get("name", ""))]

        if not exigidas:
            return {"aprovacao": None}

        runtime = self._get_runtime()
        if not runtime:
            return {"aprovacao": None}

        aprovacao = runtime._registrar_execucao_aprovacao(estado, exigidas)

        _registrar_io_por_id(
            estado,
            "gate_input",
            "Ações mutáveis solicitadas: " + ", ".join(c["name"] for c in exigidas),
            metadata={"tools": [c["name"] for c in exigidas], "execution_request_ids": [d.get("request_id") for d in aprovacao]},
        )

        decisao = interrupt(
            {
                "tipo": "aprovacao",
                "session_id": estado["session_id"],
                "turn": estado["current_turn"],
                "descricao": "Ações mutáveis solicitadas: " + ", ".join(c["name"] for c in exigidas),
                "execution_request_ids": [d.get("request_id") for d in aprovacao],
                "requests": aprovacao,
            }
        )

        _registrar_io_por_id(
            estado,
            "gate_output",
            f"Decisão humana: {'aprovado' if decisao.get('aprovado') else 'rejeitado'}",
            metadata={"decisao": decisao},
        )

        # Live status: gate step
        live = estado.setdefault("live_status", {"phase": "idle", "steps": []})
        _adicionar_step(
            live, "gate",
            f"Gate: {', '.join(c['name'] for c in exigidas)} -> {'aprovado' if decisao.get('aprovado') else 'rejeitado'}",
            phase="gate",
            tools=[c["name"] for c in exigidas],
            result="approved" if decisao.get("aprovado") else "rejected",
        )
        _salvar_live_status(estado["session_id"], live)

        if not decisao.get("aprovado"):
            negadas = {c["name"] for c in exigidas}
            permitidas = [c for c in chamadas if c.get("name") not in negadas]
            revisada = AIMessage(
                content=ultima.content or "",
                tool_calls=permitidas,
                id=ultima.id,
            )
            return {"messages": [revisada], "aprovacao": decisao}

        return {"aprovacao": decisao}