"""Roteador de provedores de LLM com suporte a BYOK.

Decide, por tenant e plano, se a chamada vai para o provedor da
plataforma ou para o proprio (BYOK). A chave e injetada apenas
na camada de transporte HTTP, nunca exposta ao agente.

Suporta callbacks de observabilidade para capturar prompt, resposta,
reasoning e metricas de cada chamada LLM.
"""

import logging
import time

import httpx
from django.conf import settings

from billing_byok.models import TenantByokConfig
from billing_byok.services.vault import obter_adaptador_vault

logger = logging.getLogger(__name__)

PROVEDORES_BYOK = {
    "openai": "openai",
    "deepseek": "deepseek",
    "azure": "azure",
    "ollama": "ollama",
    "groq": "groq",
    "nvidia": "nvidia",
    "grok": "grok",
    "openrouter": "openrouter",
    "together": "together",
    "fireworks": "fireworks",
    "perplexity": "perplexity",
    "deepinfra": "deepinfra",
    "google": "google",
    "bedrock": "bedrock",
    "alibaba": "alibaba",
    "maritaca": "maritaca",
}
PROVEDORES_PLATAFORMA = {
    "openai": "openai",
    "anthropic": "anthropic",
    "deepseek": "deepseek",
}


class RoteadorLLM:
    """Roteia a chamada para o provedor correto e calcula custo."""

    def __init__(self):
        self.vault = obter_adaptador_vault()

    def resolver_provedor(self, tenant_id):
        """Retorna o provedor ativo (BYOK ou plataforma) e a config.

        Hierarquia:
        1. TenantByokConfig do tenant
        2. Provedor padrao do harness (settings)
        """
        try:
            config = TenantByokConfig.objects.select_related("plan", "tenant").get(
                tenant_id=tenant_id
            )
        except TenantByokConfig.DoesNotExist:
            config = None

        if config and config.byok_enabled and config.byok_provider:
            return config.byok_provider, config

        provider = getattr(settings, "HARNESS_DEFAULT_PROVIDER", "openai")
        return provider, config

    def _headers(self, provider, api_key, base_url=None):
        if provider == "anthropic":
            return {"x-api-key": api_key, "anthropic-version": "2023-06-01"}
        if provider == "azure":
            return {"api-key": api_key}
        if provider == "google":
            return {"x-goog-api-key": api_key}
        if provider == "bedrock":
            return {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        return {"Authorization": f"Bearer {api_key}"}

    def _chat_path(self, provider, config):
        if provider == "anthropic":
            return "v1/messages"
        if provider == "azure":
            base = (config.byok_api_base_url or "").rstrip("/")
            return f"{base}/openai/deployments/{config.byok_model_name}/chat/completions?api-version=2024-02-01"
        if provider == "ollama":
            return "api/chat"
        if provider == "google":
            model = (config.byok_model_name or "gemini-2.5-flash") if config else "gemini-2.5-flash"
            return f"models/{model}:generateContent"
        if provider == "bedrock":
            return "converse"
        return "v1/chat/completions"

    def _base_url(self, provider, config):
        if provider == "anthropic":
            return "https://api.anthropic.com"
        if provider == "azure":
            return ""
        if provider == "ollama":
            return config.byok_api_base_url or "http://localhost:11434"
        if provider == "deepseek":
            return config.byok_api_base_url or "https://api.deepseek.com"
        if provider == "groq":
            return config.byok_api_base_url or "https://api.groq.com/openai"
        if provider == "nvidia":
            return config.byok_api_base_url or "https://integrate.api.nvidia.com/v1"
        if provider == "grok":
            return config.byok_api_base_url or "https://api.x.ai/v1"
        if provider == "openrouter":
            return config.byok_api_base_url or "https://openrouter.ai/api/v1"
        if provider == "together":
            return config.byok_api_base_url or "https://api.together.xyz/v1"
        if provider == "fireworks":
            return config.byok_api_base_url or "https://api.fireworks.ai/inference/v1"
        if provider == "perplexity":
            return config.byok_api_base_url or "https://api.perplexity.ai"
        if provider == "deepinfra":
            return config.byok_api_base_url or "https://api.deepinfra.com/v1/openai"
        if provider == "google":
            return config.byok_api_base_url or "https://generativelanguage.googleapis.com/v1beta"
        if provider == "bedrock":
            return config.byok_api_base_url or "https://bedrock-runtime.us-east-1.amazonaws.com"
        if provider == "alibaba":
            return config.byok_api_base_url or "https://dashscope-intl.aliyuncs.com/compatible-mode"
        if provider == "maritaca":
            return config.byok_api_base_url or "https://chat.maritaca.ai/api"
        return "https://api.openai.com"

    def _tokens_body(self, provider, messages, max_tokens):
        if provider == "anthropic":
            return {
                "model": self.plan_model(provider, None),
                "max_tokens": max_tokens,
                "messages": messages,
            }
        if provider == "google":
            contents = []
            for msg in messages:
                role = "user" if msg.get("role") in ("user", "system") else "model"
                contents.append({"role": role, "parts": [{"text": msg.get("content", "")}]})
            return {"contents": contents}
        if provider == "bedrock":
            system_msgs = [m for m in messages if m.get("role") == "system"]
            non_system = [m for m in messages if m.get("role") != "system"]
            body = {
                "modelId": self.plan_model(provider, None),
                "messages": [{"role": m.get("role", "user"), "content": [{"text": m.get("content", "")}]} for m in non_system],
                "inferenceConfig": {"maxTokens": max_tokens},
            }
            if system_msgs:
                body["system"] = [{"text": m.get("content", "")} for m in system_msgs]
            return body
        return {"model": self.plan_model(provider, None), "messages": messages, "max_tokens": max_tokens}

    def plan_model(self, provider, config):
        """Resolve o nome do modelo para o provedor.

        Hierarquia:
        1. Config do tenant (se disponivel)
        2. Sem fallback — obrigatório configurar o modelo
        """
        if config and config.byok_model_name:
            return config.byok_model_name
        defaults = {
            "openai": "gpt-4o-mini",
            "anthropic": "claude-3-5-haiku-latest",
            "deepseek": "deepseek-chat",
            "groq": "llama-3.1-70b-versatile",
            "nvidia": "meta/llama-3.1-70b-instruct",
            "grok": "grok-2",
            "openrouter": "meta-llama/llama-3.1-70b-instruct",
            "together": "meta-llama/llama-3.1-70b-instruct",
            "fireworks": "accounts/fireworks/models/llama-v3p1-70b-instruct",
            "perplexity": "llama-3.1-sonar-small-128k-online",
            "deepinfra": "meta-llama/Meta-Llama-3.1-70B-Instruct",
            "ollama": "llama3.1",
            "google": "gemini-2.5-flash",
            "bedrock": "anthropic.claude-3-5-haiku-20241022-v1:0",
            "alibaba": "qwen-plus",
            "maritaca": "sabia-4-thinking",
        }
        return defaults.get(provider, settings.HARNESS_DEFAULT_MODEL)

    def chamar(self, tenant_id, messages, max_tokens=4096):
        """Executa a chamada de chat no provedor ativo e devolve a resposta.

        Suporta callback de observabilidade para capturar prompt, resposta
        e reasoning de cada chamada LLM.
        """
        provider, config = self.resolver_provedor(tenant_id)

        if provider in PROVEDORES_BYOK:
            vault_ref = config.byok_api_key_vault_ref if config else None
        else:
            vault_ref = config.platform_api_key_vault_ref if config else None

        if not vault_ref:
            raise RoteamentoError(
                f"Sem chave de API configurada para {provider}. "
                "Configure no painel de billing ou defina HARNESS_DEFAULT_PROVIDER no .env."
            )

        api_key = self.vault.get_secret(vault_ref)
        base = self._base_url(provider, config)
        url = f"{base}/{self._chat_path(provider, config)}"

        headers = self._headers(provider, api_key, config.byok_api_base_url if config else None)
        body = self._tokens_body(provider, messages, max_tokens)

        modelo = self.plan_model(provider, config)

        # Callback de observabilidade
        callback = _obter_callback()
        metadados = None
        if callback:
            metadados = callback.antes_da_chamada(tenant_id, messages, max_tokens)

        inicio = time.monotonic()
        try:
            resp = httpx.post(url, headers=headers, json=body, timeout=60)
            resp.raise_for_status()
        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code
            if status in (401, 403):
                raise ChaveInvalida(f"Chave invalida para {provider}.") from exc
            if status == 429:
                raise RateLimit(f"Rate limit atingido para {provider}.") from exc
            raise RoteamentoError(f"Provedor {provider} respondeu {status}.") from exc
        except httpx.TimeoutException as exc:
            raise RoteamentoError(f"Timeout ao chamar {provider}.") from exc
        finally:
            duracao_ms = int((time.monotonic() - inicio) * 1000)

        dados = resp.json()
        resultado = self._extrair_resposta(provider, dados)

        # Registrar no callback de observabilidade
        if callback and metadados:
            callback.depois_da_chamada(metadados, resultado, provider, modelo)

        return resultado

    def _extrair_resposta(self, provider, dados):
        if provider == "anthropic":
            content = "".join(b.get("text", "") for b in dados.get("content", []))
            tokens = dados.get("usage", {})
        elif provider == "google":
            candidates = dados.get("candidates", [])
            content = candidates[0]["content"]["parts"][0]["text"] if candidates else ""
            usage = dados.get("usageMetadata", {})
            tokens = {
                "prompt_tokens": usage.get("promptTokenCount", 0),
                "completion_tokens": usage.get("candidatesTokenCount", 0),
                "total_tokens": usage.get("totalTokenCount", 0),
            }
        elif provider == "bedrock":
            output = dados.get("output", {})
            content_parts = output.get("message", {}).get("content", [])
            content = "".join(p.get("text", "") for p in content_parts)
            usage = dados.get("usage", {})
            tokens = {
                "prompt_tokens": usage.get("inputTokens", 0),
                "completion_tokens": usage.get("outputTokens", 0),
                "total_tokens": usage.get("totalTokens", 0),
            }
        else:
            content = dados["choices"][0]["message"]["content"]
            tokens = dados.get("usage", {})
        return {
            "content": content,
            "usage": {
                "prompt_tokens": tokens.get("prompt_tokens", 0),
                "completion_tokens": tokens.get("completion_tokens", 0),
                "total_tokens": tokens.get("total_tokens", 0),
            },
        }


def _obter_callback():
    """Obtem callback de observabilidade se disponivel."""
    try:
        from observabilidade.callback_roteador import CallbackRoteador

        return CallbackRoteador()
    except ImportError:
        return None


class RoteamentoError(Exception):
    """Erro geral de roteamento de LLM."""


class ChaveInvalida(RoteamentoError):
    """Chave de API inválida ou sem permissão."""


class RateLimit(RoteamentoError):
    """Limite de requisições atingido no provedor."""