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
    _autorizada_por_broker,
    _salvar_live_status,
)

logger = logging.getLogger(__name__)


class FerramentaNode(BaseNode):
    """Node que executa as tool_calls inline na thread principal."""

    def __call__(self, estado: EstadoReact) -> dict[str, Any]:
        # T122 fail-closed: gate/decisão bloqueando → zero execução
        aprovacao = estado.get("aprovacao")
        if aprovacao:
            status = str(aprovacao.get("status") or "").lower()
            if status in {"denied", "forbidden", "not_found"}:
                return self._bloquear(estado, aprovacao)
            if aprovacao.get("executar") is False:
                return self._bloquear(estado, aprovacao)
            if not aprovacao.get("aprovado", True):
                return self._bloquear(estado, aprovacao)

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

            # T132: decisão do broker é obrigatória ANTES de invocar (fail-closed)
            autorizada, motivo_bloqueio = _autorizada_por_broker(estado, nome)

            if not autorizada:
                conteudo = f"Execução bloqueada: {motivo_bloqueio}"
                logger.warning(
                    "[S:%s] TOOL BLOQUEADA (broker) | %s | %s",
                    estado["session_id"][:8],
                    nome,
                    motivo_bloqueio,
                )
            elif ferramenta is None:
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
                estado["session_id"][:8],
                tag_tool,
                nome,
                duracao_tool,
                str(args)[:100],
                len(conteudo),
            )

            # Live status: tool step
            if conteudo.startswith("Execução bloqueada"):
                status_tool = "denied"
            elif "Erro" in conteudo or "não encontrada" in conteudo:
                status_tool = "erro"
            else:
                status_tool = "ok"
            _adicionar_step(
                live,
                "tool",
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

    def _bloquear(self, estado: EstadoReact, aprovacao: dict) -> dict[str, Any]:
        """Responde às tools com bloqueio sem invocar nenhuma (T122)."""
        ultima = estado["messages"][-1]
        chamadas = list(getattr(ultima, "tool_calls", None) or [])
        live = estado.setdefault("live_status", {"phase": "idle", "steps": []})
        motivo = str(
            aprovacao.get("reason")
            or aprovacao.get("motivo")
            or aprovacao.get("status")
            or "bloqueado"
        )
        respostas = []
        for chamada in chamadas:
            nome = chamada.get("name", "")
            id_chamada = chamada.get("id", f"call_{uuid.uuid4().hex[:12]}")
            _adicionar_step(
                live,
                "tool",
                f"Bloqueou {nome} -> denied ({motivo})",
                phase="tool",
                tool_name=nome,
                result="denied",
            )
            respostas.append(
                ToolMessage(
                    content=f"Execução bloqueada: {motivo}",
                    tool_call_id=id_chamada,
                    name=nome,
                )
            )
        _salvar_live_status(estado["session_id"], live)
        logger.warning(
            "[S:%s] TOOL BLOQUEADA pelo gate/broker | %s | motivo=%s",
            estado["session_id"][:8],
            ", ".join(c.get("name", "") for c in chamadas),
            motivo,
        )
        return {"messages": respostas}
