# TRACE: 008-alta-coesao-baixo-acoplamento | Node agente: LLM invoke + retry + live_status | sha256:b2c3d4e5
"""AgenteNode: Chama LLM com ferramentas, retry transiente, registra live_status."""

from __future__ import annotations

import logging
import time
from typing import Any

from langchain_core.messages import AIMessage
from langgraph.types import Command

from agente_runtime.grafo.nodes.base import BaseNode
from agente_runtime.grafo.react_loop_helpers import (
    EstadoReact,
    _adicionar_step,
    _salvar_live_status,
)
from billing_byok.services.roteador import RoteadorLLM, RoteamentoError
from billing_byok.services.pricing import calcular_custo_llm

logger = logging.getLogger(__name__)


class AgenteNode(BaseNode):
    """Node que invoca o LLM com ferramentas vinculadas."""

    MAX_TENTATIVAS = 3

    def __call__(self, estado: EstadoReact) -> dict[str, Any]:
        session_id = estado["session_id"][:8]
        turno = estado["current_turn"]

        # Constrói modelo (pode lançar RoteamentoError)
        runtime = self._get_runtime()
        if not runtime:
            logger.warning("[S:%s] Runtime não disponível", session_id)
            return {"status": "FAILED", "aprovacao": {"erro": "Runtime não disponível"}}

        try:
            modelo = runtime.model_builder(estado["tenant_id"], tools=self.tools)
        except RoteamentoError as exc:
            logger.warning("[S:%s] Sem modelo disponivel: %s", session_id, exc)
            return {"status": "FAILED", "aprovacao": {"erro": str(exc)}}

        # Live status: thinking
        live = estado.setdefault("live_status", {"phase": "idle", "steps": []})
        _adicionar_step(
            live, "thinking",
            f"Turno {turno}: LLM processando {len(estado['messages'])} mensagens...",
            phase="thinking",
            turn=turno,
            message_count=len(estado["messages"]),
        )
        _salvar_live_status(session_id, live)

        ultimo_erro = None

        for tentativa in range(self.MAX_TENTATIVAS):
            inicio = time.monotonic()
            try:
                resposta = modelo.invoke(list(estado["messages"]))
                duracao_ms = int((time.monotonic() - inicio) * 1000)

                # Custo e tokens
                model_info = getattr(resposta, "response_metadata", {})
                provider_name = model_info.get("provider", "unknown")
                model_name_resposta = model_info.get("model_name", "unknown")
                tokens = getattr(resposta, "usage_metadata", None) or {}
                usage = {
                    "prompt_tokens": tokens.get("input_tokens", 0),
                    "completion_tokens": tokens.get("output_tokens", 0),
                    "cached_tokens": tokens.get("cached_tokens", 0),
                }
                custo = calcular_custo_llm(provider_name, model_name_resposta, usage)

                tokens_in = usage["prompt_tokens"]
                tokens_out = usage["completion_tokens"]
                has_tools = bool(getattr(resposta, "tool_calls", None))

                logger.info(
                    "[S:%s] LLM ok | turno=%d | %dms | %d+%d tokens | custo=$%.4f | tools=%s",
                    session_id, turno, duracao_ms, tokens_in, tokens_out, custo, has_tools,
                )

                # Live status: llm step
                live = estado.setdefault("live_status", {"phase": "idle", "steps": []})
                tool_calls_list = [tc.get("name", "") for tc in (getattr(resposta, "tool_calls", None) or [])]
                model_name = getattr(resposta, "response_metadata", {}).get("model_name", "LLM")
                desc_llm = f"LLM respondeu no turno {turno}"
                if tool_calls_list:
                    desc_llm += f" | chamou: {', '.join(tool_calls_list)}"
                _adicionar_step(
                    live, "llm",
                    desc_llm,
                    phase="llm",
                    model=model_name,
                    duration_ms=duracao_ms,
                    input_tokens=tokens_in,
                    output_tokens=tokens_out,
                    tool_calls=tool_calls_list,
                    has_tools=has_tools,
                )
                _salvar_live_status(session_id, live)

                return {
                    "messages": [resposta],
                    "current_turn": turno + 1,
                    "accumulated_cost": estado["accumulated_cost"] + custo,
                    "status": "RUNNING",
                }

            except Exception as exc:  # noqa: BLE001
                ultimo_erro = exc
                erro_str = str(exc)
                eh_transitorio = any(
                    cod in erro_str.lower()
                    for cod in [
                        "503", "429", "500", "502",
                        "timeout", "timed out", "deadline exceeded",
                        "unavailable", "overloaded", "rate limit",
                        "resource exhausted", "service unavailable",
                        "internal error", "deadline_exceeded",
                    ]
                )
                if eh_transitorio and tentativa < self.MAX_TENTATIVAS - 1:
                    delay = 2 ** tentativa  # 1s, 2s, 4s
                    logger.warning(
                        "[S:%s] LLM erro transitorio (tentativa %d/%d): %s | retry em %ds",
                        session_id, tentativa + 1, self.MAX_TENTATIVAS, exc, delay,
                    )
                    time.sleep(delay)
                    continue

                logger.warning("[S:%s] LLM falha: %s", session_id, exc)
                return {"status": "FAILED", "aprovacao": {"erro": erro_str}}

        logger.error("[S:%s] LLM falhou apos %d tentativas: %s", session_id, self.MAX_TENTATIVAS, ultimo_erro)
        return {"status": "FAILED", "aprovacao": {"erro": str(ultimo_erro)}}