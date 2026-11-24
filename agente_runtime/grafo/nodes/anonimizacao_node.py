# TRACE: 008-alta-coesao-baixo-acoplamento | Nó de anonimização PII para o grafo ReAct. | sha256:c6fcc624
# TRACE: 008-alta-coesao-baixo-acoplamento | Anonimização PII no grafo React | sha256:pendente
"""Nó de anonimização PII para o grafo ReAct.

Intercepta mensagens antes de enviar para o LLM externo, anonimizando
dados pessoais sensíveis (CPF, CNPJ, email, telefone, CEP, cartão de crédito).

A desanonimização é feita apenas para exibição interna (nunca para o LLM).
"""

from __future__ import annotations

import logging
import weakref
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import StructuredTool

from agente_runtime.grafo.nodes.base import BaseNode
from agente_runtime.grafo.react_loop_helpers import (
    EstadoReact,
    _adicionar_step,
)
from agente_runtime.services.anonimizacao import (
    anonimizar_para_llm,
    desmascarar_pii,
    detectar_pii,
)

logger = logging.getLogger(__name__)


class AnonimizacaoNode(BaseNode):
    """Node que anonimiza PII em mensagens antes de enviar para o LLM.

    Processa todas as mensagens do estado, substituindo dados pessoais
    por tokens reversíveis. O mapa de desanonimização é armazenado no
    estado para uso posterior na exibição ao usuário.
    """

    def __init__(
        self,
        tools: list[StructuredTool] | None = None,
        runtime_ref: weakref.ref | None = None,
    ):
        self.tools = tools or []
        self.runtime_ref = runtime_ref

    def __call__(self, estado: EstadoReact) -> dict[str, Any]:
        sessao_id = estado.get("session_id", "")
        tenant_id = estado.get("tenant_id", "")
        politica_ia = estado.get("politica_ia") or {}

        # Só anonimiza se rede externa ou dados sensíveis externos
        # estiverem permitidos (ou seja, se vamos enviar para LLM externo)
        rede_externa = politica_ia.get("rede_externa_permitida", False)
        dados_sensiveis_externo = politica_ia.get("dados_sensiveis_externo_permitido", False)

        if not rede_externa and not dados_sensiveis_externo:
            # Não envia para LLM externo, não precisa anonimizar
            return {}

        mensagens = estado.get("messages", [])
        if not mensagens:
            return {}

        mensagens_anonimas = []
        tem_pii = False

        for msg in mensagens:
            # Obtém conteúdo da mensagem (pode ser objeto LangChain ou dict)
            if isinstance(msg, dict):
                conteudo = msg.get("content", "")
                _role = msg.get("role", "")
                _msg_id = msg.get("id", "")
                _additional_kwargs = msg.get("additional_kwargs", {})
                _tool_calls = msg.get("tool_calls", None)
                _tool_call_id = msg.get("tool_call_id", "")
                _name = msg.get("name", "")
            else:
                conteudo = getattr(msg, "content", "")
                _role = getattr(msg, "type", "") or getattr(msg, "role", "")
                _msg_id = getattr(msg, "id", "")
                _additional_kwargs = getattr(msg, "additional_kwargs", {})
                _tool_calls = getattr(msg, "tool_calls", None) or []
                _tool_call_id = getattr(msg, "tool_call_id", "")
                _name = getattr(msg, "name", "")

            if not conteudo:
                mensagens_anonimas.append(msg)
                continue

            # Verifica se tem PII
            if detectar_pii(conteudo):
                # Anonimiza
                resultado = anonimizar_para_llm(conteudo, sessao_id, tenant_id)
                if resultado["tem_pii"]:
                    tem_pii = True
                    conteudo_anonimo = resultado["texto_anonimizado"]
                    msg_anonima = self._criar_mensagem_anonima(msg, conteudo_anonimo)
                    mensagens_anonimas.append(msg_anonima)
                else:
                    mensagens_anonimas.append(msg)
            else:
                mensagens_anonimas.append(msg)

        # Salva o mapa de desanonimização no estado para uso posterior
        if tem_pii:
            from django.core.cache import cache

            from agente_runtime.services.anonimizacao import (
                _chave_cache,
            )

            chave_cache = _chave_cache(sessao_id, tenant_id)
            mapa = cache.get(chave_cache, {})
            estado["mapa_anonimizacao"] = mapa

            _adicionar_step(
                estado.setdefault("live_status", {"phase": "idle", "steps": []}),
                "anonimizacao",
                f"PII anonimizada: {len(mapa)} campo(s) protegido(s)",
                phase="anonimizacao",
                tem_pii=True,
            )

        return {"messages": mensagens_anonimas}

    def _criar_mensagem_anonima(self, mensagem_original, novo_conteudo: str):
        """Cria uma cópia da mensagem com conteúdo anonimizado."""
        # Se é um dict (do estado), cria um dicionário; senão, cria objeto LangChain
        if isinstance(mensagem_original, dict):
            return {
                "role": mensagem_original.get("role", "user"),
                "content": novo_conteudo,
                "id": mensagem_original.get("id", ""),
                "tool_call_id": mensagem_original.get("tool_call_id", ""),
                "name": mensagem_original.get("name", ""),
                "additional_kwargs": mensagem_original.get("additional_kwargs", {}),
                "tool_calls": mensagem_original.get("tool_calls", None),
            }

        kwargs = {
            "content": novo_conteudo,
            "additional_kwargs": getattr(mensagem_original, "additional_kwargs", {}),
        }

        # Preserva tool_call_id para ToolMessage
        if isinstance(mensagem_original, ToolMessage):
            kwargs["tool_call_id"] = getattr(mensagem_original, "tool_call_id", "")
            kwargs["name"] = getattr(mensagem_original, "name", "")

        if isinstance(mensagem_original, HumanMessage):
            return HumanMessage(**kwargs)
        elif isinstance(mensagem_original, AIMessage):
            kwargs["tool_calls"] = getattr(mensagem_original, "tool_calls", None) or []
            return AIMessage(**kwargs)
        elif isinstance(mensagem_original, SystemMessage):
            return SystemMessage(**kwargs)
        elif isinstance(mensagem_original, ToolMessage):
            return ToolMessage(**kwargs)
        else:
            return mensagem_original


class DesanonimizacaoNode(BaseNode):
    """Node que desanima mensagens do LLM para exibição ao usuário.

    Restaura os dados pessoais originais a partir dos tokens anonimizados,
    permitindo que o usuário veja o conteúdo completo.

    Isso deve ser aplicado APENAS na exibição final, nunca antes de enviar
    para o LLM.
    """

    def __init__(
        self,
        tools: list[StructuredTool] | None = None,
        runtime_ref: weakref.ref | None = None,
    ):
        self.tools = tools or []
        self.runtime_ref = runtime_ref

    def __call__(self, estado: EstadoReact) -> dict[str, Any]:
        sessao_id = estado.get("session_id", "")
        tenant_id = estado.get("tenant_id", "")
        mapa = estado.get("mapa_anonimizacao", {})

        if not mapa:
            return {}

        mensagens = estado.get("messages", [])
        if not mensagens:
            return {}

        mensagens_desanonimizadas = []

        for msg in mensagens:
            conteudo = getattr(msg, "content", "")
            if not conteudo:
                mensagens_desanonimizadas.append(msg)
                continue

            # Verifica se contém tokens de anonimização
            if (
                "[CPF_" in conteudo
                or "[CNPJ_" in conteudo
                or "[EMAIL_" in conteudo
                or "[TEL_" in conteudo
                or "[CEP_" in conteudo
                or "[CARTÃO_" in conteudo
            ):
                conteudo_desanonimizado = desmascarar_pii(conteudo, sessao_id, tenant_id, mapa)
                # Cria cópia da mensagem com conteúdo desanonimizado
                mensagem_anonima = self._criar_mensagem_desanonimizada(msg, conteudo_desanonimizado)
                mensagens_desanonimizadas.append(mensagem_anonima)
            else:
                mensagens_desanonimizadas.append(msg)

        return {"messages": mensagens_desanonimizadas}

    def _criar_mensagem_desanonimizada(self, mensagem_original, novo_conteudo: str):
        """Cria uma cópia da mensagem com conteúdo desanonimizado."""
        # Se é um dict (do estado), cria um dicionário; senão, cria objeto LangChain
        if isinstance(mensagem_original, dict):
            return {
                "role": mensagem_original.get("role", "user"),
                "content": novo_conteudo,
                "id": mensagem_original.get("id", ""),
                "tool_call_id": mensagem_original.get("tool_call_id", ""),
                "name": mensagem_original.get("name", ""),
                "additional_kwargs": mensagem_original.get("additional_kwargs", {}),
                "tool_calls": mensagem_original.get("tool_calls", None),
            }

        kwargs = {
            "content": novo_conteudo,
            "additional_kwargs": getattr(mensagem_original, "additional_kwargs", {}),
        }

        if isinstance(mensagem_original, HumanMessage):
            return HumanMessage(**kwargs)
        elif isinstance(mensagem_original, AIMessage):
            kwargs["tool_calls"] = getattr(mensagem_original, "tool_calls", None) or []
            return AIMessage(**kwargs)
        elif isinstance(mensagem_original, SystemMessage):
            return SystemMessage(**kwargs)
        elif isinstance(mensagem_original, ToolMessage):
            kwargs["tool_call_id"] = getattr(mensagem_original, "tool_call_id", "")
            kwargs["name"] = getattr(mensagem_original, "name", "")
            return ToolMessage(**kwargs)
        else:
            return mensagem_original
