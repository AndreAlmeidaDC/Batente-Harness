# TRACE: 008-alta-coesao-baixo-acoplamento | FalhaFerramentaNode: encerra o ciclo quando uma tool falha repetidamente. | sha256:75f0dc2d
"""FalhaFerramentaNode: encerra o ciclo quando uma tool falha repetidamente.

Substitui o loop infinito de erro por um desfecho explícito e amigável:
o usuário recebe o motivo do encerramento (qual tool, quantas tentativas) e
as opções de seguir (revisar dados, tentar de novo ou acionar um humano).
O LLM não é chamado de novo — o nó assume a resposta final.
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


class FalhaFerramentaNode(BaseNode):
    """Fecha a invocação com mensagem amigável após falhas repetidas de tool."""

    def __call__(self, estado: EstadoReact) -> dict[str, Any]:
        ultima = estado["messages"][-1]
        chamadas = list(getattr(ultima, "tool_calls", None) or [])
        falhas = estado.get("falhas_tool") or {}
        limite = int(estado.get("max_falhas_tool", 3) or 3)

        # Tools que excederam o limite: prioriza as chamadas pendentes.
        excedidas = [
            (chamada.get("name", ""), int(falhas.get(chamada.get("name", ""), 0)))
            for chamada in chamadas
            if int(falhas.get(chamada.get("name", ""), 0)) >= limite
        ]
        if not excedidas:
            excedidas = [(nome, int(qtd)) for nome, qtd in falhas.items() if int(qtd) >= limite]

        nomes = ", ".join(nome for nome, _ in excedidas) or "a ferramenta solicitada"
        quantidade = max((qtd for _, qtd in excedidas), default=limite)
        motivo = (
            f"Encerrei este ciclo porque a ferramenta '{nomes}' falhou "
            f"{quantidade} vez(es) seguida(s), atingindo o limite de {limite}. "
            "Para não repetir a mesma ação sem sucesso, parei aqui."
        )
        mensagem = (
            f"Não consegui concluir a solicitação com sucesso. {motivo}\n\n"
            "O que você pode fazer:\n"
            "- Revisar os dados ou o pedido e tentar novamente;\n"
            "- Verificar permissões, caminho de arquivo ou conexão da ferramenta;\n"
            "- Acionar uma pessoa responsável para dar seguimento manualmente."
        )

        revisada = AIMessage(content=mensagem, tool_calls=[], id=ultima.id)
        live = estado.setdefault("live_status", {"phase": "idle", "steps": []})
        _adicionar_step(
            live,
            "falha_tool",
            motivo,
            phase="falha_tool",
            result="encerrado_por_falhas",
            tools=[nome for nome, _ in excedidas],
            falhas=quantidade,
            limite=limite,
        )
        _salvar_live_status(estado["session_id"], live)
        _registrar_io_por_id(
            estado,
            "gate_output",
            mensagem,
            metadata={
                "motivo": "falha_tool",
                "tools": [nome for nome, _ in excedidas],
                "falhas": quantidade,
                "limite": limite,
            },
        )

        return {
            "messages": [revisada],
            "status": "COMPLETED",
            "aprovacao": None,
            "terminal_motivo": motivo,
            "live_status": live,
        }
