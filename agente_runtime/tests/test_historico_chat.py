# TRACE: 008-alta-coesao-baixo-acoplamento | Histórico do chat: reducer real e roundtrip de ids (item 12 da auditoria 2.0). | sha256:4bc398cb
"""Histórico do chat: reducer real e roundtrip de ids (item 12 da auditoria 2.0).

Cinco garantias do relato: acumulação de 2 turnos, id preservado no
roundtrip serializar→_para_mensagem, ferramenta não apaga a pergunta,
checkpointer não duplica a partir da segunda mensagem e system message não
vaza para o ``state_data``.
"""

from typing import get_args, get_type_hints

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.graph.message import add_messages

from agente_runtime.grafo.react_loop_helpers import (
    EstadoReact,
    _para_mensagem,
    _serializar_estado,
)


def _roundtrip(estado: dict) -> list:
    """Persiste e restaura o histórico como o checkpointer faz entre turnos."""
    dados = _serializar_estado(estado)
    return [_para_mensagem(m) for m in dados["messages"]]


def test_reducer_e_a_funcao_add_messages():
    """O campo messages usa a FUNÇÃO add_messages — a string não reduz nada."""
    # get_type_hints(include_extras) resolve as annotations adiadas e mantém o Annotated
    metadata = get_args(get_type_hints(EstadoReact, include_extras=True)["messages"])
    assert add_messages in metadata


def test_mensagens_acumulam_em_dois_turnos():
    """Duas rodadas completas coexistem no histórico restaurado."""
    historico: list = []
    for pergunta, resposta in (
        ("primeira pergunta", "primeira resposta"),
        ("segunda pergunta", "segunda resposta"),
    ):
        historico = add_messages(historico, [HumanMessage(content=pergunta)])
        historico = _roundtrip({"messages": historico})
        historico = add_messages(historico, [AIMessage(content=resposta)])
        historico = _roundtrip({"messages": historico})

    assert [m.content for m in historico] == [
        "primeira pergunta",
        "primeira resposta",
        "segunda pergunta",
        "segunda resposta",
    ]


def test_roundtrip_preserva_id_das_mensagens():
    """O id real vai para o state_data (``msg_id``) e volta na restauração."""
    originais = [
        HumanMessage(content="oi", id="h-123"),
        AIMessage(content="olá", id="a-456"),
    ]
    dados = _serializar_estado({"messages": originais})
    assert [m.get("msg_id") for m in dados["messages"]] == ["h-123", "a-456"]

    restauradas = _roundtrip({"messages": originais})
    assert [m.id for m in restauradas] == ["h-123", "a-456"]


def test_ferramenta_nao_apaga_a_pergunta():
    """O ToolMessage entra por cima sem remover a pergunta do usuário."""
    historico = _roundtrip(
        {"messages": [HumanMessage(content="quantos tickets abertos?", id="h1")]}
    )
    ai = AIMessage(
        content="",
        id="a1",
        tool_calls=[
            {"name": "analise_sql", "args": {"sql": "select 1"}, "id": "c1", "type": "tool_call"}
        ],
    )
    historico = add_messages(historico, [ai])
    historico = add_messages(historico, [ToolMessage(content="42", tool_call_id="c1", id="t1")])

    assert any(m.type == "human" and m.content == "quantos tickets abertos?" for m in historico)
    assert any(m.type == "tool" and m.content == "42" for m in historico)


def test_checkpointer_nao_duplica_apos_restore():
    """Reentregar a mesma mensagem já persistida substitui, não duplica."""
    turno1 = [
        HumanMessage(content="oi", id="h1"),
        AIMessage(content="olá", id="a1"),
    ]
    persistidas = _roundtrip({"messages": turno1})

    merged = add_messages(list(turno1), persistidas)
    assert len(merged) == 2


def test_system_message_nao_vaza_no_state_data():
    """O prompt de sistema é reconstruído por turno e nunca é persistido."""
    dados = _serializar_estado(
        {
            "messages": [
                SystemMessage(content="persona secreta do agente", id="system-prompt"),
                HumanMessage(content="oi", id="h1"),
            ]
        }
    )
    assert [m["role"] for m in dados["messages"]] == ["user"]
    assert "persona secreta" not in str(dados["messages"])
