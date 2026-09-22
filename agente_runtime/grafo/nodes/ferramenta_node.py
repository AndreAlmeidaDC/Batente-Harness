# TRACE: 008-alta-coesao-baixo-acoplamento | Node ferramenta: execução tools + auditoria | sha256:d4e5f6a7
"""FerramentaNode: Executa tool_calls, registra ToolCallLog, AgentTraceEvent, live_status."""

from __future__ import annotations

import logging
import time
import uuid
from typing import Any

from langchain_core.messages import ToolMessage

from agente_runtime.grafo.nodes.base import BaseNode
from agente_runtime.grafo.react_loop_helpers import (
    EstadoReact,
    _adicionar_step,
    _salvar_live_status,
)

logger = logging.getLogger(__name__)


class FerramentaNode(BaseNode):
    """Node que executa as tool_calls inline na thread principal."""

    def __call__(self, estado: EstadoReact) -> dict[str, Any]:
        ultima = estado["messages"][-1]
        chamadas = list(getattr(ultima, "tool_calls", None) or [])
        por_nome = {t.name: t for t in self.tools}
        respostas = []
        live = estado.setdefault("live_status", {"phase": "idle", "steps": []})

        for chamada in chamadas:
            nome = chamada.get("name", "")
            args = chamada.get("args", {})
            id_chamada = chamada.get("id", f"call_{uuid.uuid4().hex[:12]}")
            thought_signature = chamada.get("thought_signature")
            ferramenta = por_nome.get(nome)
            inicio_tool = time.monotonic()

            if ferramenta is None:
                conteudo = f"Ferramenta não encontrada: {nome}"
            else:
                try:
                    resultado = ferramenta.invoke(args)
                    conteudo = resultado if isinstance(resultado, str) else str(resultado)
                except Exception as exc:  # noqa: BLE001
                    conteudo = f"Erro ao executar {nome}: {exc}"

            duracao_tool = int((time.monotonic() - inicio_tool) * 1000)

            # Log da execução
            is_mcp = nome.startswith("mcp_") or nome.startswith("mcp.")
            tag_tool = "MCP" if is_mcp else "TOOL"
            logger.info(
                "[S:%s] %s %s | %dms | args=%s | resultado=%d chars",
                estado["session_id"][:8], tag_tool, nome, duracao_tool,
                str(args)[:100], len(conteudo),
            )

            # Live status: tool step
            erro = "Erro" in conteudo or "não encontrada" in conteudo
            status_tool = "erro" if erro else "ok"
            _adicionar_step(
                live, "tool",
                f"Executou {nome} -> {status_tool} ({len(conteudo)} chars)",
                phase="tool",
                tool_name=nome,
                duration_ms=duracao_tool,
                result_chars=len(conteudo),
                result_preview=conteudo[:150],
                result=status_tool,
            )
            _salvar_live_status(estado["session_id"], live)

            # ToolMessage com thought_signature (Gemini)
            tool_msg_kwargs = {
                "content": conteudo,
                "tool_call_id": id_chamada,
                "name": nome,
            }
            if thought_signature:
                tool_msg_kwargs["additional_kwargs"] = {"thought_signature": thought_signature}

            respostas.append(ToolMessage(**tool_msg_kwargs))

        return {"messages": respostas}