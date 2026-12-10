# TRACE: 008-alta-coesao-baixo-acoplamento | DecidirParaleloNode: Roteamento condicional para blueprint com paralelismo. | sha256:ff16462e
# TRACE: 008-alta-coesao-baixo-acoplamento | DecidirParaleloNode: roteamento condicional para execução paralela de sub-agentes | sha256:placeholder
"""DecidirParaleloNode: Roteamento condicional para blueprint com paralelismo.

Estende o roteamento do DecidirReflexivoNode: quando o estado tem
``atividades_paralelas`` não processadas, roteia para o nó paralelo (fork).
Quando há ``sessoes_filhas_ids`` pendentes, roteia para o nó de join (aguarda
agregação). Caso contrário, segue o roteamento reflexivo padrão.
"""

from __future__ import annotations

from langgraph.graph import END

from agente_runtime.grafo.nodes.decidir_node import deve_encerrar_por_falhas
from agente_runtime.grafo.nodes.decidir_reflexivo import DecidirReflexivoNode
from agente_runtime.grafo.react_loop_helpers import EstadoReact


class DecidirParaleloNode(DecidirReflexivoNode):
    """Roteamento que insere nós de paralelismo (fork/join) antes do reflexivo."""

    def __call__(self, estado: EstadoReact) -> str:
        ultima = estado["messages"][-1]
        tem_tools = bool(getattr(ultima, "tool_calls", None))

        # 1. Se há atividades paralelas a disparar → fork.
        if estado.get("atividades_paralelas") and not estado.get("sessoes_filhas_ids"):
            return "paralelo"

        # 2. Se há sub-sessões filhas pendentes → join (aguarda agregação).
        if estado.get("sessoes_filhas_ids") and estado.get(
            "sessoes_filhas_concluidas", 0
        ) < estado.get("sessoes_filhas_total", 0):
            return "join"

        # 3. Se acabou de voltar do join (não há mais filhas pendentes) → segue reflexivo/padrão.
        if tem_tools and deve_encerrar_por_falhas(estado):
            return "falha_tool"
        if tem_tools and estado["current_turn"] < estado["max_turns"]:
            return "gate"
        if tem_tools:
            return "limite"

        # Sem tool_calls: resposta final do assistente.
        if estado.get("modo_reflexivo", False):
            return "reflexao"

        return END
