# TRACE: 008-alta-coesao-baixo-acoplamento | Aviso de turnos por input (nao bloqueante) sem trava na sessao aberta. | sha256:00000001
"""Testes unitários do aviso de turnos por input.

Cobertura:
- ``DecidirNode`` não trava mais por ``max_turns`` (teto absoluto só na
  rede de seguranca) e roteia para ``limite`` quando o input atual atinge
  o ``limite_aviso_turnos`` (aviso nao-bloqueante, por input).
- ``LimiteNode`` emite aviso "continuar ou reformular?" por input (resumível)
  e bloqueio absoluto somente no teto ``max_turns``.
"""

from __future__ import annotations

from langchain_core.messages import AIMessage

from agente_runtime.grafo.nodes.decidir_node import DecidirNode
from agente_runtime.grafo.nodes.limite_node import LimiteNode


def _node(cls, tools=None):
    """Instancia um node sem runtime (não é necessário nestes testes puros)."""
    return cls(tools or [], None)


def _estado(**sobrepoe):
    base = {
        "messages": [],
        "current_turn": 0,
        "max_turns": 600,
        "max_turns_total": 600,
        "turno_inicio_input": 0,
        "limite_aviso_turnos": None,
        "aviso_turnos_input_enviado": False,
        "live_status": {"phase": "idle", "steps": []},
        "session_id": "sessao-teste",
    }
    base.update(sobrepoe)
    return base


class TestDecidirNodeSemTravaDeTurno:
    def test_sem_tool_calls_encerrar(self):
        estado = _estado(messages=[AIMessage(content="ok")])
        assert _node(DecidirNode)(estado) == "__end__"

    def test_com_tool_calls_abaixo_do_limite_vai_para_gate(self):
        estado = _estado(
            messages=[AIMessage(content="x", tool_calls=[{"name": "t", "args": {}, "id": "1"}])],
            current_turn=3,
        )
        assert _node(DecidirNode)(estado) == "gate"

    def test_teto_absoluto_atingido_vai_para_limite(self):
        estado = _estado(
            messages=[AIMessage(content="x", tool_calls=[{"name": "t", "args": {}, "id": "1"}])],
            current_turn=600,
            max_turns=600,
        )
        assert _node(DecidirNode)(estado) == "limite"

    def test_input_atinge_limite_aviso_vai_para_limite_nao_bloqueante(self):
        estado = _estado(
            messages=[AIMessage(content="x", tool_calls=[{"name": "t", "args": {}, "id": "1"}])],
            current_turn=20,
            turno_inicio_input=0,
            limite_aviso_turnos=20,
        )
        assert _node(DecidirNode)(estado) == "limite"

    def test_ja_avisou_este_input_segue_para_gate_sem_repetir(self):
        estado = _estado(
            messages=[AIMessage(content="x", tool_calls=[{"name": "t", "args": {}, "id": "1"}])],
            current_turn=25,
            turno_inicio_input=0,
            limite_aviso_turnos=20,
            aviso_turnos_input_enviado=True,
        )
        assert _node(DecidirNode)(estado) == "gate"

    def test_sem_limite_aviso_nunca_trava_por_turno_do_input(self):
        estado = _estado(
            messages=[AIMessage(content="x", tool_calls=[{"name": "t", "args": {}, "id": "1"}])],
            current_turn=100,
            turno_inicio_input=0,
            limite_aviso_turnos=None,
            max_turns=600,
        )
        assert _node(DecidirNode)(estado) == "gate"


class TestLimiteNode:
    def test_aviso_por_input_emite_continuar_ou_reformular(self):
        estado = _estado(
            messages=[
                AIMessage(content="parcial", tool_calls=[{"name": "t", "args": {}, "id": "1"}])
            ],
            current_turn=20,
            turno_inicio_input=0,
            limite_aviso_turnos=20,
        )
        resultado = _node(LimiteNode)(estado)
        assert resultado["status"] == "COMPLETED"
        assert resultado["terminal_motivo"] == "pausa por aviso de turnos do input (resumível)"
        assert "continuar" in resultado["messages"][0].content
        assert "reformular" in resultado["messages"][0].content
        assert resultado["live_status"]["steps"][-1]["eh_aviso_por_input"] is True
        assert estado["aviso_turnos_input_enviado"] is True

    def test_teto_absoluto_bloqueio_definitivo(self):
        estado = _estado(
            messages=[AIMessage(content="x", tool_calls=[{"name": "t", "args": {}, "id": "1"}])],
            current_turn=600,
            max_turns=600,
            max_turns_total=600,
            turno_inicio_input=0,
            limite_aviso_turnos=None,
        )
        resultado = _node(LimiteNode)(estado)
        assert resultado["status"] == "COMPLETED"
        assert "limite absoluto" in resultado["terminal_motivo"]
        assert resultado["live_status"]["steps"][-1]["pode_continuar"] is False

    def test_aviso_por_input_pode_continuar(self):
        estado = _estado(
            messages=[AIMessage(content="x", tool_calls=[{"name": "t", "args": {}, "id": "1"}])],
            current_turn=20,
            turno_inicio_input=0,
            limite_aviso_turnos=20,
        )
        resultado = _node(LimiteNode)(estado)
        assert resultado["live_status"]["steps"][-1]["pode_continuar"] is True
        assert resultado["live_status"]["steps"][-1]["turnos_input"] == 20
