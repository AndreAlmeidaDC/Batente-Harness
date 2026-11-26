# TRACE: 008-alta-coesao-baixo-acoplamento | LimiteNode: aviso nao-bloqueante por input e teto absoluto de seguranca (T127). | sha256:97538353
"""LimiteNode: fecha a invocacao com aviso nao-bloqueante por input ou teto absoluto.

Dois modos:

1. Aviso por input (nao bloqueante): o input do usuario consumiu
   ``limite_aviso_turnos`` sem resposta final. Pausa graciosamente (COMPLETED,
   resumível) e avisa o humano: continuar ou reformular? A sessao nao fica
   travada — o usuario envia ``continuar`` para retomar ou uma nova mensagem
   para reformular. A marca ``aviso_turnos_input_enviado`` evita repetir o
   aviso dentro do mesmo input.

2. Teto absoluto de seguranca: ``max_turns`` atingido (rede de seguranca
   contra loop infinito). Bloqueio definitivo da sessao.
"""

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
    """Fecha a invocacao quando o orçamento de turnos da etapa estoura."""

    def __call__(self, estado: EstadoReact) -> dict[str, Any]:
        ultima = estado["messages"][-1]
        max_turns = int(estado.get("max_turns", 600))
        teto_total = int(estado.get("max_turns_total", max_turns))
        turno = int(estado.get("current_turn", 0))
        turno_inicio = int(estado.get("turno_inicio_input", 0))
        turnos_input = turno - turno_inicio
        limite_aviso = estado.get("limite_aviso_turnos")
        ja_avisou = bool(estado.get("aviso_turnos_input_enviado"))
        teto_absoluto = turno >= max_turns

        eh_aviso_por_input = (
            not teto_absoluto
            and limite_aviso is not None
            and int(limite_aviso) >= 1
            and turnos_input >= int(limite_aviso)
        )

        if eh_aviso_por_input:
            # Aviso por input: nao bloqueante, pausa resumível.
            motivo = (
                f"Aviso de turnos deste input: usou {turnos_input} turnos "
                f"e ainda não consegui concluir. Deseja continuar ou reformular?"
            )
            terminal_motivo = "pausa por aviso de turnos do input (resumível)"
            resultado_step = "aviso_turnos_input"
            pode_continuar = True
            content = getattr(ultima, "content", "") or ""
            aviso = (
                "\n\n---\n"
                f"⚠️ **Aviso de turnos deste input** ({turnos_input} turnos usados neste input, sem resposta ainda).\n"
                "Deseja que eu **continue** de onde parei ou prefere **reformular** a solicitação?\n"
                "Envie **continuar** para retomar ou escreva uma nova mensagem."
            )
            content = (content + aviso).strip() if content else motivo
            # Marca como avisado para nao repetir dentro deste mesmo input.
            estado["aviso_turnos_input_enviado"] = True
        elif teto_absoluto:
            # Teto absoluto de seguranca: bloqueio definitivo.
            motivo = (
                f"Limite absoluto de {teto_total} turnos da sessao atingido; "
                "nao e possivel continuar automaticamente (rede de seguranca)."
            )
            terminal_motivo = f"limite absoluto de {teto_total} turnos atingido"
            resultado_step = "max_turns_total"
            pode_continuar = False
            content = getattr(ultima, "content", "") or ""
            content = content or motivo
        else:
            # Limite generico (rede de seguranca T127): pausar e pedir continuar.
            motivo = (
                f"Orçamento de turnos atingido ({turno} turnos). "
                "Envie 'continuar' para prosseguir de onde parei."
            )
            terminal_motivo = "pausa por limite de turnos da etapa (resumível)"
            resultado_step = "pausa_resumivel"
            pode_continuar = True
            content = getattr(ultima, "content", "") or ""
            aviso = (
                "\n\n---\n"
                f"⏸️ **Pausa por orçamento de turnos** ({turno} turnos usados). "
                "Ainda não concluí. Envie **continuar** para eu retomar de onde parei."
            )
            content = (content + aviso).strip() if content else motivo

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
            turnos_input=turnos_input,
            eh_aviso_por_input=eh_aviso_por_input,
        )
        _salvar_live_status(estado["session_id"], live)
        _registrar_io_por_id(
            estado,
            "gate_output",
            motivo,
            metadata={
                "motivo": "max_turns",
                "turns": turno,
                "turnos_input": turnos_input,
                "pode_continuar": pode_continuar,
                "eh_aviso_por_input": eh_aviso_por_input,
            },
        )

        return {
            "messages": [revisada],
            "status": "COMPLETED",
            "aprovacao": None,
            "terminal_motivo": terminal_motivo,
            "live_status": live,
        }
