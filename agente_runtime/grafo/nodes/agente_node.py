# TRACE: 008-alta-coesao-baixo-acoplamento | `AgenteNode` — LLM + retry + live_status steps | sha256:e3e045c6
"""AgenteNode: Chama LLM com ferramentas, retry transiente, registra live_status."""

from __future__ import annotations

import logging
import time
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.types import Command

from agente_runtime.grafo.modelo import provider_do_modelo
from agente_runtime.grafo.nodes.base import BaseNode
from agente_runtime.grafo.politica_guardrails import verificar_provedor_llm
from agente_runtime.grafo.react_loop_helpers import (
    EstadoReact,
    _adicionar_step,
    _salvar_live_status,
)
from agente_runtime.services.anonimizacao import anonimizar_para_llm, detectar_pii
from billing_byok.services.roteador import RoteadorLLM, RoteamentoError
from billing_byok.services.pricing import calcular_custo_llm

logger = logging.getLogger(__name__)


class AgenteNode(BaseNode):
    """Node que invoca o LLM com ferramentas vinculadas."""

    MAX_TENTATIVAS = 3

    def __call__(self, estado: EstadoReact) -> dict[str, Any]:
        session_id = estado["session_id"][:8]
        turno = estado["current_turn"]

        # T148: anti-runaway de orçamento — bloqueia a próxima chamada de
        # LLM quando o custo acumulado da sessão já estourou o limite
        # (o ObservadorDeCusto só protege o start da task, não o meio do grafo).
        limite = estado.get("budget_limit")
        if limite is not None and float(estado.get("accumulated_cost") or 0.0) >= float(limite):
            acumulado = float(estado.get("accumulated_cost") or 0.0)
            motivo = f"Orçamento da sessão excedido: ${acumulado:.4f} >= ${float(limite):.2f}."
            logger.warning("[S:%s] %s", session_id, motivo)
            live = estado.setdefault("live_status", {"phase": "idle", "steps": []})
            _adicionar_step(
                live,
                "limite_orcamento",
                motivo,
                phase="limite_orcamento",
                result="orcamento_excedido",
                accumulated_cost=acumulado,
                budget_limit=float(limite),
            )
            _salvar_live_status(estado["session_id"], live)
            return {
                "messages": [AIMessage(content=motivo, tool_calls=[])],
                "status": "FAILED",
                "aprovacao": {"erro": motivo},
                "terminal_motivo": "orcamento_da_sessao_excedido",
                # O step do limite precisa voltar no estado: sem ele, `_persistir`
                # não carimba o trace e o polling não mostra o motivo (T106/T165).
                "live_status": live,
            }

        # Guardrail de Política de IA: verificar provedor LLM antes de construir o modelo.
        política = estado.get("politica_ia") or {}
        provedores_permitidos = política.get("provedores_permitidos", [])
        if not provedores_permitidos:
            logger.warning(
                "[S:%s] Nenhum provedor LLM autorizado pela política (fail-closed).", session_id
            )
            return {
                "status": "FAILED",
                "aprovacao": {
                    "erro": "Nenhum provedor de LLM autorizado pela política do tenant (fail-closed)."
                },
            }

        # Resolve o provedor que será usado para esta chamada.
        try:
            provedor_resolvido, _config = RoteadorLLM().resolver_provedor(estado["tenant_id"])
        except Exception as exc:  # noqa: BLE001
            logger.warning("[S:%s] Falha ao resolver provedor: %s", session_id, exc)
            return {"status": "FAILED", "aprovacao": {"erro": str(exc)}}

        if provedor_resolvido not in provedores_permitidos:
            logger.warning(
                "[S:%s] Provedor '%s' não autorizado pela política (fail-closed).",
                session_id,
                provedor_resolvido,
            )
            return {
                "status": "FAILED",
                "aprovacao": {
                    "erro": f"Provedor de LLM '{provedor_resolvido}' não está autorizado pela política do tenant."
                },
            }

        # Constrói modelo (pode lançar RoteamentoError)
        runtime = self._get_runtime()
        if not runtime:
            logger.warning("[S:%s] Runtime não disponível", session_id)
            return {"status": "FAILED", "aprovacao": {"erro": "Runtime não disponível"}}

        try:
            # T145: o template leva o model_config próprio (fallback: tenant).
            modelo = runtime.model_builder(
                estado["tenant_id"],
                tools=self.tools,
                agent_template_id=estado.get("agent_template_id"),
            )
        except RoteamentoError as exc:
            logger.warning("[S:%s] Sem modelo disponivel: %s", session_id, exc)
            return {"status": "FAILED", "aprovacao": {"erro": str(exc)}}

        # Live status: thinking
        live = estado.setdefault("live_status", {"phase": "idle", "steps": []})
        _adicionar_step(
            live,
            "thinking",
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
                # ── Anonimização PII antes de enviar mensagens para LLM externo ──
                politica = estado.get("politica_ia") or {}
                rede_externa = politica.get("rede_externa_permitida", False)
                dados_sensiveis_externo = politica.get("dados_sensiveis_externo_permitido", False)
                if rede_externa or dados_sensiveis_externo:
                    mensagens_anonimas = []
                    sessao_id = estado.get("session_id", "")
                    for msg in estado["messages"]:
                        conteudo = getattr(msg, "content", "") or ""
                        if detectar_pii(conteudo) and sessao_id:
                            anon = anonimizar_para_llm(conteudo, sessao_id)
                            conteudo = anon["texto_anonimizado"]
                            # Guarda o mapa no state_data para exibição interna
                            mapa_existente = estado.get("mapa_anonimizacao", {})
                            mapa_existente[sessao_id] = anon["mapa_desmascaramento"]
                            estado["mapa_anonimizacao"] = mapa_existente
                        # Cria uma cópia da mensagem com conteúdo anonimizado
                        if isinstance(msg, HumanMessage):
                            mensagens_anonimas.append(
                                HumanMessage(
                                    content=conteudo, additional_kwargs=msg.additional_kwargs
                                )
                            )
                        elif isinstance(msg, AIMessage):
                            mensagens_anonimas.append(
                                AIMessage(
                                    content=conteudo,
                                    tool_calls=getattr(msg, "tool_calls", None) or [],
                                    additional_kwargs=msg.additional_kwargs,
                                )
                            )
                        elif isinstance(msg, SystemMessage):
                            mensagens_anonimas.append(
                                SystemMessage(
                                    content=conteudo, additional_kwargs=msg.additional_kwargs
                                )
                            )
                        elif isinstance(msg, ToolMessage):
                            mensagens_anonimas.append(
                                ToolMessage(
                                    content=conteudo,
                                    tool_call_id=getattr(msg, "tool_call_id", ""),
                                    name=getattr(msg, "name", ""),
                                    additional_kwargs=msg.additional_kwargs,
                                )
                            )
                        else:
                            mensagens_anonimas.append(msg)
                    mensagens_para_llm = mensagens_anonimas
                else:
                    mensagens_para_llm = estado["messages"]

                resposta = modelo.invoke(list(mensagens_para_llm))
                duracao_ms = int((time.monotonic() - inicio) * 1000)

                # Custo e tokens — provider/modelo reais da chamada (T146):
                # response_metadata quando existe, senão inferido do model
                # instanciado (cobre o modelo do agente — T145).
                model_info = getattr(resposta, "response_metadata", {}) or {}
                provider_name = model_info.get("provider") or provider_do_modelo(modelo)
                model_name_resposta = (
                    model_info.get("model_name")
                    or getattr(getattr(modelo, "bound", modelo), "model_name", None)
                    or getattr(getattr(modelo, "bound", modelo), "model", None)
                    or "unknown"
                )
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
                    session_id,
                    turno,
                    duracao_ms,
                    tokens_in,
                    tokens_out,
                    custo,
                    has_tools,
                )

                # Live status: llm step
                live = estado.setdefault("live_status", {"phase": "idle", "steps": []})
                tool_calls_list = [
                    tc.get("name", "") for tc in (getattr(resposta, "tool_calls", None) or [])
                ]
                model_name = getattr(resposta, "response_metadata", {}).get("model_name", "LLM")
                desc_llm = f"LLM respondeu no turno {turno}"
                if tool_calls_list:
                    desc_llm += f" | chamou: {', '.join(tool_calls_list)}"
                _adicionar_step(
                    live,
                    "llm",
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

                # T146: persiste traço + custo reais (CustoRecurso,
                # AgentTraceEvent, SessionIO e débito na sessão).
                registrar = getattr(runtime, "registrar_chamada_llm", None)
                if callable(registrar):
                    try:
                        registrar(
                            estado=estado,
                            resposta=resposta,
                            duracao_ms=duracao_ms,
                            provider=provider_name,
                            modelo=model_name_resposta,
                            custo=custo,
                            usage=usage,
                        )
                    except Exception:  # noqa: BLE001
                        logger.exception("[S:%s] Falha ao persistir chamada LLM", session_id)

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
                        "503",
                        "429",
                        "500",
                        "502",
                        "timeout",
                        "timed out",
                        "deadline exceeded",
                        "unavailable",
                        "overloaded",
                        "rate limit",
                        "resource exhausted",
                        "service unavailable",
                        "internal error",
                        "deadline_exceeded",
                    ]
                )
                if eh_transitorio and tentativa < self.MAX_TENTATIVAS - 1:
                    delay = 2**tentativa  # 1s, 2s, 4s
                    logger.warning(
                        "[S:%s] LLM erro transitorio (tentativa %d/%d): %s | retry em %ds",
                        session_id,
                        tentativa + 1,
                        self.MAX_TENTATIVAS,
                        exc,
                        delay,
                    )
                    time.sleep(delay)
                    continue

                logger.warning("[S:%s] LLM falha: %s", session_id, exc)
                return {"status": "FAILED", "aprovacao": {"erro": erro_str}}

        logger.error(
            "[S:%s] LLM falhou apos %d tentativas: %s", session_id, self.MAX_TENTATIVAS, ultimo_erro
        )
        return {"status": "FAILED", "aprovacao": {"erro": str(ultimo_erro)}}
