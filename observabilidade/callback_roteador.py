# TRACE: 008-alta-coesao-baixo-acoplamento | Callback para instrumentacao do RoteadorLLM (httpx direto). | sha256:15ef8cda
"""Callback para instrumentacao do RoteadorLLM (httpx direto).

O RoteadorLLM usa httpx.post() diretamente, sem LangChain.
Este modulo fornece hooks para capturar prompt, resposta, reasoning
e exportar via OpenTelemetry.

Uso:
    callback = CallbackRoteador()
    callback.antes_da_chamada(tenant_id, messages, max_tokens)
    # ... httpx.post() ...
    callback.depois_da_chamada(tenant_id, resultado, duracao_ms)
"""

from __future__ import annotations

import logging
import time
from typing import Any

logger = logging.getLogger(__name__)


def _extrair_raciocinio(resposta: dict) -> str:
    """Extrai reasoning/thinking da resposta do LLM.

    Suporta:
    - DeepSeek: resposta["reasoning_content"]
    - Claude: resposta["thinking"]
    - OpenAI: resposta["reasoning"] (futuro)

    Returns:
        Texto do raciocinio ou string vazia.
    """
    if not isinstance(resposta, dict):
        return ""

    # DeepSeek
    rc = resposta.get("reasoning_content")
    if rc:
        return str(rc)

    # Claude thinking
    thinking = resposta.get("thinking")
    if thinking:
        return str(thinking)

    # Checar dentro de content se e array (Anthropic format)
    content = resposta.get("content")
    if isinstance(content, list):
        for bloco in content:
            if isinstance(bloco, dict) and bloco.get("type") == "thinking":
                return str(bloco.get("thinking", ""))

    return ""


# Conteúdo de prompt/resposta NÃO vai para o span: a política de conformidade
# anonimiza prompts (LGPD/observabilidade.compliance) e exportar o texto
# para um coletor externo criaria uma segunda cópia sem controle de retenção.
_ATRIBUTOS_SPAN = (
    ("harness.tenant_id", "tenant_id"),
    ("llm.provider", "provider"),
    ("llm.model", "modelo"),
    ("llm.prompt_tokens", "prompt_tokens"),
    ("llm.completion_tokens", "completion_tokens"),
    ("llm.total_tokens", "total_tokens"),
    ("llm.duration_ms", "duracao_ms"),
    ("gen_ai.usage.total_tokens", "total_tokens"),
)


def _emitir_span(dados: dict[str, Any]) -> None:
    """Publica a chamada LLM como span OTLP (Phoenix/Coletor).

    No-op quando o OpenTelemetry está desligado ou indisponível: a
    observabilidade nunca pode derrubar uma chamada de LLM.
    """
    from observabilidade.instrumentador import obter_tracer

    tracer = obter_tracer()
    if tracer is None:
        return

    try:
        with tracer.start_as_current_span("harness.llm.call") as span:
            for atributo, chave in _ATRIBUTOS_SPAN:
                valor = dados.get(chave)
                if valor is not None:
                    span.set_attribute(atributo, valor)
            if dados.get("raciocinio"):
                span.add_event("llm.reasoning")
    except Exception:  # pragma: no cover - degradação silenciosa por design
        logger.debug("Falha ao emitir span de LLM", exc_info=True)


class CallbackRoteador:
    """Callback para instrumentar chamadas do RoteadorLLM."""

    def antes_da_chamada(self, tenant_id: str, messages: list, max_tokens: int) -> dict[str, Any]:
        """Registra inicio da chamada LLM.

        Args:
            tenant_id: ID do tenant
            messages: Lista de mensagens enviadas
            max_tokens: Limite de tokens

        Returns:
            Dict com metadados da chamada (usar no depois_da_chamada)
        """
        return {
            "tenant_id": tenant_id,
            "inicio": time.monotonic(),
            "qtd_mensagens": len(messages),
            "max_tokens": max_tokens,
        }

    def depois_da_chamada(
        self,
        metadados: dict[str, Any],
        resposta: dict[str, Any],
        provider: str = "",
        modelo: str = "",
    ) -> dict[str, Any]:
        """Registra fim da chamada LLM e extrai dados relevantes.

        Args:
            metadados: Dict retornado por antes_da_chamada
            resposta: Resposta do LLM (dict com content, usage)
            provider: Nome do provedor
            modelo: Nome do modelo

        Returns:
            Dict com dados completos da chamada para auditoria
        """
        duracao_ms = int((time.monotonic() - metadados["inicio"]) * 1000)
        usage = resposta.get("usage", {})
        raciocinio = _extrair_raciocinio(resposta)

        dados = {
            "tenant_id": metadados["tenant_id"],
            "duracao_ms": duracao_ms,
            "prompt_tokens": usage.get("prompt_tokens", 0),
            "completion_tokens": usage.get("completion_tokens", 0),
            "total_tokens": usage.get("total_tokens", 0),
            "provider": provider,
            "modelo": modelo,
            "resposta": resposta.get("content", ""),
            "raciocinio": raciocinio,
        }

        logger.debug(
            "LLM %s/%s: %d tokens em %dms",
            provider,
            modelo,
            dados["total_tokens"],
            duracao_ms,
        )

        _emitir_span(dados)
        return dados
