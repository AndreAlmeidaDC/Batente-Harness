# TRACE: 008-alta-coesao-baixo-acoplamento | Testes da pré-validação de argumentos e da política de erro de ferramenta. | sha256:b3d63aab
"""Testes da pré-validação de argumentos e da política de erro de ferramenta.

Unitários puros (sem banco): exercitam ``FerramentaNode`` com tools fake,
``deve_encerrar_por_falhas`` e ``FalhaFerramentaNode``.
"""

from typing import ClassVar

import pytest
from langchain_core.messages import AIMessage
from langchain_core.tools import BaseTool
from pydantic import BaseModel

from agente_runtime.grafo.nodes import ferramenta_node as modulo_ferramenta
from agente_runtime.grafo.nodes.decidir_node import deve_encerrar_por_falhas
from agente_runtime.grafo.nodes.falha_ferramenta_node import FalhaFerramentaNode
from agente_runtime.grafo.nodes.ferramenta_node import (
    FerramentaNode,
    _validar_args_ferramenta,
)


class ArgsFake(BaseModel):
    """Schema de exemplo para a tool fake."""

    caminho: str
    conteudo: str = ""


class ToolFake:
    """Tool fake mínima consumida pelo ``FerramentaNode`` (duck typing)."""

    name = "calcular"
    args_schema = ArgsFake
    metadata = {"tool_category": "builtin"}

    def __init__(self, resultado=None):
        self.chamadas = 0
        self._resultado = resultado if resultado is not None else {"ok": True}

    def invoke(self, args):
        self.chamadas += 1
        return self._resultado


def _estado(msg, **extra):
    estado = {
        "session_id": "sessao-teste-1234",
        "current_turn": 1,
        "messages": [msg],
        "politica_ia": {"categorias_tools_permitidas": ["builtin"], "tools_proibidas": []},
        "live_status": {"phase": "idle", "steps": []},
        "falhas_tool": {},
        "max_falhas_tool": 3,
    }
    estado.update(extra)
    return estado


def _msg_tool(args, nome="calcular"):
    return AIMessage(
        content="",
        tool_calls=[{"name": nome, "args": args, "id": "call_1"}],
    )


class ArgsContado(BaseModel):
    """Schema que conta quantas vezes é construído."""

    construcoes: ClassVar[int] = 0
    caminho: str

    def __init__(self, **data):
        type(self).construcoes += 1
        super().__init__(**data)


class ToolLangChain(BaseTool):
    """``BaseTool`` real: valida os args em ``_parse_input``."""

    name: str = "calcular"
    description: str = "tool fake de teste"
    args_schema: type[BaseModel] = ArgsContado
    chamadas: int = 0
    metadata: dict = {"tool_category": "builtin"}

    def _run(self, caminho: str) -> str:
        self.chamadas += 1
        return f"conteudo de {caminho}"


@pytest.fixture
def broker_liberado(monkeypatch):
    """Libera o broker para o node executar sem aprovação humana."""
    monkeypatch.setattr(
        modulo_ferramenta, "_autorizada_por_broker", lambda estado, nome: (True, "")
    )


# ── Pré-validação Pydantic ───────────────────────────────────────────────


def test_validar_args_aceita_schema_valido():
    ok, motivo = _validar_args_ferramenta(ToolFake(), {"caminho": "a.txt"})
    assert ok is True
    assert motivo == ""


def test_validar_args_rejeita_campo_obrigatorio_ausente():
    ok, motivo = _validar_args_ferramenta(ToolFake(), {})
    assert ok is False
    assert "caminho" in motivo


def test_arg_invalido_nao_invoca_tool(broker_liberado):
    tool = ToolFake()
    node = FerramentaNode([tool], lambda: None)
    estado = _estado(_msg_tool({}))

    resultado = node(estado)

    assert tool.chamadas == 0
    assert resultado["falhas_tool"]["calcular"] == 1
    resposta = resultado["messages"][0]
    assert "ERRO" in resposta.content
    assert "caminho" in resposta.content


# ── Sucesso x erro da tool ───────────────────────────────────────────────


def test_sucesso_marca_status_e_zera_contador(broker_liberado):
    tool = ToolFake(resultado={"ok": True})
    node = FerramentaNode([tool], lambda: None)
    estado = _estado(_msg_tool({"caminho": "a.txt"}), falhas_tool={"calcular": 2})

    resultado = node(estado)

    assert tool.chamadas == 1
    assert resultado["falhas_tool"]["calcular"] == 0
    assert "SUCESSO" in resultado["messages"][0].content


def test_erro_da_tool_incrementa_contador(broker_liberado):
    tool = ToolFake(resultado={"erro": "falha simulada"})
    node = FerramentaNode([tool], lambda: None)
    estado = _estado(_msg_tool({"caminho": "a.txt"}))

    resultado = node(estado)

    assert tool.chamadas == 1
    assert resultado["falhas_tool"]["calcular"] == 1
    assert "ERRO" in resultado["messages"][0].content


def test_marcador_de_erro_informa_tentativa_e_limite(broker_liberado):
    """O LLM precisa da contagem para decidir quando parar de insistir."""
    tool = ToolFake(resultado={"erro": "falha simulada"})
    node = FerramentaNode([tool], lambda: None)
    estado = _estado(_msg_tool({"caminho": "a.txt"}))

    resultado = node(estado)

    assert "falha 1/3" in resultado["messages"][0].content


def test_base_tool_valida_uma_vez_por_chamada(broker_liberado):
    """``BaseTool`` já valida em ``_parse_input``; a pré-validação não repete."""
    ArgsContado.construcoes = 0
    tool = ToolLangChain()
    node = FerramentaNode([tool], lambda: None)
    estado = _estado(_msg_tool({"caminho": "a.txt"}))

    resultado = node(estado)

    assert tool.chamadas == 1
    assert ArgsContado.construcoes == 1
    assert "SUCESSO" in resultado["messages"][0].content


def test_base_tool_com_arg_invalido_nao_executa(broker_liberado):
    """A validação do LangChain mantém o fail-closed e a mensagem legível."""
    tool = ToolLangChain()
    node = FerramentaNode([tool], lambda: None)
    estado = _estado(_msg_tool({}))

    resultado = node(estado)

    assert tool.chamadas == 0
    conteudo = resultado["messages"][0].content
    assert "Erro de validação de argumentos" in conteudo
    assert "caminho" in conteudo
    assert "falha 1/3" in conteudo
    assert resultado["falhas_tool"]["calcular"] == 1


def test_sucesso_com_texto_erro_nao_vira_status_erro(broker_liberado):
    """Sucesso cujo payload cita "erro" continua sendo sucesso na trilha."""
    tool = ToolFake(resultado={"arquivos": ["relatorio_erro.txt"]})
    node = FerramentaNode([tool], lambda: None)
    estado = _estado(_msg_tool({"caminho": "a.txt"}))

    resultado = node(estado)

    ultimo_passo = estado["live_status"]["steps"][-1]
    assert ultimo_passo["result"] == "ok"
    assert "SUCESSO" in resultado["messages"][0].content
    assert resultado["falhas_tool"]["calcular"] == 0


def test_live_status_gravado_uma_vez_por_tool_mais_um_flush(broker_liberado, monkeypatch):
    """2 tool calls ⇒ 2 gravações pré-invocação + 1 flush no fim do node."""
    gravacoes = []
    monkeypatch.setattr(
        modulo_ferramenta,
        "_salvar_live_status",
        lambda sessao_id, live: gravacoes.append(list(live.get("steps", []))),
    )
    tool = ToolFake()
    node = FerramentaNode([tool], lambda: None)
    estado = _estado(
        AIMessage(
            content="",
            tool_calls=[
                {"name": "calcular", "args": {"caminho": "a.txt"}, "id": "call_1"},
                {"name": "calcular", "args": {"caminho": "b.txt"}, "id": "call_2"},
            ],
        )
    )

    resultado = node(estado)

    assert tool.chamadas == 2
    assert len(resultado["messages"]) == 2
    assert len(gravacoes) == 3
    assert [passo["tool_name"] for passo in estado["live_status"]["steps"]] == [
        "calcular",
        "calcular",
        "calcular",
        "calcular",
    ]


# ── Roteamento por limite de falhas ──────────────────────────────────────


def test_deve_encerrar_quando_atinge_limite():
    estado = {
        "messages": [_msg_tool({"caminho": "a.txt"})],
        "falhas_tool": {"calcular": 3},
        "max_falhas_tool": 3,
    }
    assert deve_encerrar_por_falhas(estado) is True


def test_nao_encerra_abaixo_do_limite():
    estado = {
        "messages": [_msg_tool({"caminho": "a.txt"})],
        "falhas_tool": {"calcular": 2},
        "max_falhas_tool": 3,
    }
    assert deve_encerrar_por_falhas(estado) is False


# ── Encerramento gracioso ────────────────────────────────────────────────


def test_falha_ferramenta_encerra_com_mensagem_amigavel():
    node = FalhaFerramentaNode([], lambda: None)
    estado = _estado(
        _msg_tool({"caminho": "a.txt"}),
        falhas_tool={"calcular": 3},
    )

    resultado = node(estado)

    assert resultado["status"] == "COMPLETED"
    content = resultado["messages"][0].content
    assert "Encerrei este ciclo" in content
    assert "calcular" in content
    assert "3" in content
    assert resultado["terminal_motivo"]
    assert resultado["aprovacao"] is None
