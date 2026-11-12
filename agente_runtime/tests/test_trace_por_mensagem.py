# TRACE: 008-alta-coesao-baixo-acoplamento | Serialização de histórico e trace por execução (T165). | sha256:13acfdf4
"""Serialização de histórico e trace por execução (T165).

Regressões do bug que zerava ``messages`` na serialização e do vínculo
trace ↔ última resposta do assistente.
"""

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from agente_runtime.grafo.react_loop_helpers import (
    _associar_trace_execucao,
    _para_mensagem,
    _serializar_estado,
)

LIVE = {
    "phase": "done",
    "steps": [
        {"type": "llm", "content": "chamada LLM"},
        {"type": "output", "content": "resposta final"},
    ],
}


class TestSerializacaoHistorico:
    """``_serializar_estado`` reconstrói a lista de mensagens."""

    def test_serializa_historico_completo(self):
        """Mensagens do estado viram dicts (regressão: lista zerada)."""
        estado = {
            "messages": [HumanMessage(content="oi"), AIMessage(content="ola")],
            "status": "RUNNING",
        }
        dados = _serializar_estado(estado)
        assert [m["role"] for m in dados["messages"]] == ["user", "assistant"]
        assert dados["messages"][1]["content"] == "ola"
        assert estado["status"] == "RUNNING"

    def test_pula_mensagens_de_system(self):
        """System prompt não vaza para o histórico persistido."""
        estado = {
            "messages": [
                SystemMessage(content="voce e um assistente"),
                HumanMessage(content="oi"),
            ]
        }
        dados = _serializar_estado(estado)
        assert [m["role"] for m in dados["messages"]] == ["user"]

    def test_estado_sem_mensagens_nao_quebra(self):
        """Estado vazio serializa sem exceção."""
        dados = _serializar_estado({"status": "COMPLETED"})
        assert dados["messages"] == []


class TestTraceExecucao:
    """``_associar_trace_execucao`` marca só a resposta final."""

    def _estado_exemplo(self):
        return {
            "messages": [
                {"role": "user", "content": "pergunta"},
                {"role": "assistant", "content": "vou consultar", "tool_calls": []},
                {"role": "tool", "content": "resultado da ferramenta"},
                {"role": "assistant", "content": "resposta final"},
            ]
        }

    def test_marca_apenas_a_resposta_final(self):
        """Trace vai na última resposta com conteúdo; intermediárias ficam sem."""
        estado = self._estado_exemplo()
        _associar_trace_execucao(estado, LIVE)
        assert estado["messages"][3]["trace"] == LIVE
        assert "trace" not in estado["messages"][1]
        assert "trace" not in estado["messages"][0]

    def test_sem_steps_nao_marca(self):
        """Execução sem steps (ou live ausente) não grava trace."""
        estado = self._estado_exemplo()
        _associar_trace_execucao(estado, {"phase": "done", "steps": []})
        _associar_trace_execucao(estado, None)
        assert not any("trace" in m for m in estado["messages"])

    def test_resposta_assistente_sem_conteudo_e_ignorada(self):
        """AI só com tool_calls (conteúdo vazio) não recebe o trace."""
        estado = {
            "messages": [
                {"role": "assistant", "content": "", "tool_calls": [{"name": "x"}]},
                {"role": "user", "content": "oi"},
            ]
        }
        _associar_trace_execucao(estado, LIVE)
        assert not any("trace" in m for m in estado["messages"])

    def test_estado_sem_chave_messages_nao_quebra(self):
        """state_data sem histórico não levanta exceção."""
        _associar_trace_execucao({}, LIVE)


class TestRoundTripTrace:
    """Trace sobrevive ao ciclo dict → mensagem → dict entre execuções."""

    def test_trace_sobrevive_round_trip(self):
        original = {"role": "assistant", "content": "ola", "trace": LIVE}
        msg = _para_mensagem(original)
        assert msg.additional_kwargs.get("trace") == LIVE
        dados = _serializar_estado({"messages": [msg]})
        assert dados["messages"][0]["trace"] == LIVE

    def test_trace_sobrevive_round_trip_com_tool_calls(self):
        original = {
            "role": "assistant",
            "content": "chamando",
            "tool_calls": [{"name": "x", "args": {}, "id": "tc1"}],
            "trace": LIVE,
        }
        msg = _para_mensagem(original)
        dados = _serializar_estado({"messages": [msg]})
        assert dados["messages"][0]["tool_calls"]
        assert dados["messages"][0]["trace"] == LIVE

    def test_mensagem_sem_trace_nao_ganha_lixo(self):
        """Round trip sem trace não introduz chave vazia."""
        msg = _para_mensagem({"role": "assistant", "content": "oi"})
        dados = _serializar_estado({"messages": [msg]})
        assert "trace" not in dados["messages"][0]
