# TRACE: 008-alta-coesao-baixo-acoplamento | `DecidirNode` — roteamento puro stateless | sha256:cda4807e
"""DecidirNode: Roteamento condicional puro (stateless)."""

from __future__ import annotations

from langgraph.graph import END

from agente_runtime.grafo.nodes.base import BaseNode
from agente_runtime.grafo.react_loop_helpers import EstadoReact


class DecidirNode(BaseNode):
    """Roteamento condicional puro (stateless).

    Regras de rota (sem trava de turnos na sessão aberta):
    - Sem tool_calls na resposta → fim (ou reflexão).
    - Com tool_calls e teto absoluto ``max_turns`` atingido → ``limite``
      (rede de segurança contra loop infinito; raro).
    - Com tool_calls e o input atual atingiu o ``limite_aviso_turnos``
      (aviso não bloqueante, por input, configurado pelo admin) → ``limite``
      com pausa resumível: avisa o humano "continuar ou reformular?".
      A marca ``aviso_turnos_input_enviado`` impede repetir o aviso no mesmo
      input; é reiniciada em cada novo ``rodar`` (novo input do usuário).
    - Caso contrário → ``gate``.
    """

    def __call__(self, estado: EstadoReact) -> str:
        ultima = estado["messages"][-1]
        tem_tools = bool(getattr(ultima, "tool_calls", None))
        if not tem_tools:
            # Sem tool_calls: resposta final do assistente.
            # ReAct + Reflexao: quando o modo reflexivo esta ativo, roteia para
            # auto-avaliacao antes de encerrar (T116-T121).
            if estado.get("modo_reflexivo", False):
                return "reflexao"
            return END

        max_turns = int(estado.get("max_turns", 600))
        if int(estado["current_turn"]) >= max_turns:
            # Teto absoluto de seguranca (rede de seguranca contra loop infinito).
            return "limite"

        # Aviso por input (nao bloqueante): turnos consumidos por este input.
        turno_inicio = int(estado.get("turno_inicio_input", 0))
        turnos_input = int(estado["current_turn"]) - turno_inicio
        limite_aviso = estado.get("limite_aviso_turnos")
        ja_avisou = bool(estado.get("aviso_turnos_input_enviado"))
        if (
            limite_aviso is not None
            and int(limite_aviso) >= 1
            and turnos_input >= int(limite_aviso)
            and not ja_avisou
        ):
            return "limite"

        return "gate"
