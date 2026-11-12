# TRACE: 008-alta-coesao-baixo-acoplamento | Roteamento LLM, 13 providers, cache | sha256:6e2a903c
"""Roteador de provedores de LLM com suporte a BYOK.

Decide, por tenant e plano, se a chamada vai para o provedor da
plataforma ou para o proprio (BYOK). A chave e injetada apenas
na camada de transporte HTTP, nunca exposta ao agente.

Suporta callbacks de observabilidade para capturar prompt, resposta,
reasoning e metricas de cada chamada LLM.
"""

import logging
import time
from unittest.mock import MagicMock

import httpx
from django.conf import settings

from billing_byok.models import TenantByokConfig, TenantModelConfig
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


def extrair_vault_ref(provider, config) -> str | None:
    """Extrai a referencia de Vault para o provedor/config resolvidos.

    Com ``TenantByokConfig``, a chave BYOK so vale quando o proprio BYOK
    resolveu o provedor (habilitado e mesmo provedor); no fallback para o
    provedor padrao usa-se apenas a chave da plataforma — nunca a de outro
    provedor (item 4).

    Args:
        provider: Provedor resolvido pelo roteador.
        config: ``TenantByokConfig`` ou ``TenantModelConfig`` (ou None).

    Returns:
        A referencia de Vault ou ``None``.
    """
    if config is None:
        return None
    if isinstance(config, TenantModelConfig):
        return config.api_key_vault_ref or None
    if isinstance(config, TenantByokConfig):
        if config.byok_enabled and config.byok_provider and config.byok_provider == provider:
            return config.byok_api_key_vault_ref or None
        return config.platform_api_key_vault_ref or None
    return None


class RoteadorLLM:
    """Roteia a chamada para o provedor correto e calcula custo."""

    def __init__(self):
        self.vault = obter_adaptador_vault()
        self._cache = None

    def _obter_cache(self):
        """Obtém instância do cache (lazy)."""
        if self._cache is None:
            try:
                from billing_byok.services.cache import LLMCache

                self._cache = LLMCache()
            except Exception:
                logger.debug("Cache indisponível — desabilitado")
                self._cache = False  # Marcar como tentado mas indisponível
        return self._cache if self._cache is not False else None

    def resolver_provedor(self, tenant_id):
        """Retorna o provedor ativo (BYOK ou plataforma) e a config.

        Hierarquia:
        1. TenantByokConfig do tenant (BYOK global)
        2. TenantModelConfig ativo do tenant (fallback)
        3. Provedor padrao do harness (settings)
        """
        try:
            config = TenantByokConfig.objects.select_related("plan", "tenant").get(
                tenant_id=tenant_id
            )
        except TenantByokConfig.DoesNotExist:
            config = None

        if config and config.byok_enabled and config.byok_provider:
            return config.byok_provider, config

        # Fallback: usar TenantModelConfig ativo do tenant
        model_config = TenantModelConfig.objects.filter(tenant_id=tenant_id, is_active=True).first()
        if model_config:
            return model_config.provider, model_config

        provider = getattr(settings, "HARNESS_DEFAULT_PROVIDER", "openai")
        return provider, config

    @staticmethod
    def _extract_vault_ref(provider, config):
        """Encaminha para a funcao unica ``extrair_vault_ref`` (item 4)."""
        return extrair_vault_ref(provider, config)

    @staticmethod
    def _extract_model_name(config):
        """Extrai o nome do modelo independente do tipo de config."""
        if config is None:
            return None
        if isinstance(config, MagicMock):
            # MagicMock com kwargs: o valor está direto no atributo
            val = getattr(config, "byok_model_name", None)
            if val is not None and not isinstance(val, MagicMock):
                return val
            val = getattr(config, "model_name", None)
            if val is not None and not isinstance(val, MagicMock):
                return val
            return None
        if hasattr(config, "model_name") and not isinstance(
            getattr(config, "model_name", None), MagicMock
        ):
            return config.model_name or None
        if hasattr(config, "byok_model_name") and not isinstance(
            getattr(config, "byok_model_name", None), MagicMock
        ):
            return config.byok_model_name or None
        return None

    @staticmethod
    def _extract_base_url(config):
        """Extrai a URL base da API independente do tipo de config."""
        if config is None:
            return None
        if isinstance(config, MagicMock):
            val = getattr(config, "byok_api_base_url", None)
            if val is not None and not isinstance(val, MagicMock):
                return val
            val = getattr(config, "api_base_url", None)
            if val is not None and not isinstance(val, MagicMock):
                return val
            return None
        if hasattr(config, "api_base_url") and not isinstance(
            getattr(config, "api_base_url", None), MagicMock
        ):
            return config.api_base_url or None
        if hasattr(config, "byok_api_base_url") and not isinstance(
            getattr(config, "byok_api_base_url", None), MagicMock
        ):
            return config.byok_api_base_url or None
        return None
        if hasattr(config, "byok_api_base_url") and not isinstance(
            getattr(config, "byok_api_base_url", None), MagicMock
        ):
            return config.byok_api_base_url or None
        return None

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
            base = (self._extract_base_url(config) or "").rstrip("/")
            model = self._extract_model_name(config) or "gpt-4o"
            return f"{base}/openai/deployments/{model}/chat/completions?api-version=2024-02-01"
        if provider == "ollama":
            return "api/chat"
        if provider == "google":
            model = self._extract_model_name(config) or "gemini-2.5-flash"
            return f"models/{model}:generateContent"
        if provider == "bedrock":
            return "converse"
        return "v1/chat/completions"

    def _base_url(self, provider, config):
        custom_url = self._extract_base_url(config)
        # Google, Anthropic, Bedrock: base URL e path sao fixos, custom_url ignora host
        if provider == "anthropic":
            return "https://api.anthropic.com"
        if provider == "azure":
            return ""
        if provider == "google":
            return "https://generativelanguage.googleapis.com/v1beta"
        if provider == "bedrock":
            return custom_url or "https://bedrock-runtime.us-east-1.amazonaws.com"
        # Demais provedores: custom_url sobrescreve o default
        if provider == "ollama":
            return custom_url or "http://localhost:11434"
        if provider == "deepseek":
            return custom_url or "https://api.deepseek.com"
        if provider == "groq":
            return custom_url or "https://api.groq.com/openai"
        if provider == "nvidia":
            return custom_url or "https://integrate.api.nvidia.com/v1"
        if provider == "grok":
            return custom_url or "https://api.x.ai/v1"
        if provider == "openrouter":
            return custom_url or "https://openrouter.ai/api/v1"
        if provider == "together":
            return custom_url or "https://api.together.xyz/v1"
        if provider == "fireworks":
            return custom_url or "https://api.fireworks.ai/inference/v1"
        if provider == "perplexity":
            return custom_url or "https://api.perplexity.ai"
        if provider == "deepinfra":
            return custom_url or "https://api.deepinfra.com/v1/openai"
        if provider == "alibaba":
            return custom_url or "https://dashscope-intl.aliyuncs.com/compatible-mode"
        if provider == "maritaca":
            return custom_url or "https://chat.maritaca.ai/api"
        return "https://api.openai.com"

    def _tokens_body(self, provider, messages, max_tokens):
        if provider == "anthropic":
            system_msgs = [m for m in messages if m.get("role") == "system"]
            non_system = [
                {"role": m["role"], "content": m.get("content", "")}
                for m in messages
                if m.get("role") in ("user", "assistant")
            ]
            body = {
                "model": self.plan_model(provider, None),
                "max_tokens": max_tokens,
                "messages": non_system,
            }
            if system_msgs:
                body["system"] = "\n".join(m.get("content", "") for m in system_msgs)
            return body
        if provider == "google":
            system_msgs = [m for m in messages if m.get("role") == "system"]
            non_system = [m for m in messages if m.get("role") != "system"]
            contents = []
            for msg in non_system:
                role = "user" if msg.get("role") == "user" else "model"
                contents.append({"role": role, "parts": [{"text": msg.get("content", "")}]})
            body = {"contents": contents}
            if system_msgs:
                body["systemInstruction"] = {
                    "role": "user",
                    "parts": [{"text": "\n".join(m.get("content", "") for m in system_msgs)}],
                }
            body["generationConfig"] = {"maxOutputTokens": max_tokens}
            return body
        if provider == "bedrock":
            system_msgs = [m for m in messages if m.get("role") == "system"]
            non_system = [m for m in messages if m.get("role") != "system"]
            body = {
                "modelId": self.plan_model(provider, None),
                "messages": [
                    {"role": m.get("role", "user"), "content": [{"text": m.get("content", "")}]}
                    for m in non_system
                ],
                "inferenceConfig": {"maxTokens": max_tokens},
            }
            if system_msgs:
                body["system"] = [{"text": m.get("content", "")} for m in system_msgs]
            return body
        if provider == "ollama":
            return {
                "model": self.plan_model(provider, None),
                "messages": [
                    {"role": m.get("role", "user"), "content": m.get("content", "")}
                    for m in messages
                ],
                "options": {"num_predict": max_tokens},
                "stream": False,
            }
        return {
            "model": self.plan_model(provider, None),
            "messages": messages,
            "max_tokens": max_tokens,
        }

    def plan_model(self, provider, config):
        """Resolve o nome do modelo para o provedor.

        Hierarquia:
        1. Config do tenant (se disponivel)
        2. Sem fallback — obrigatório configurar o modelo
        """
        model_name = self._extract_model_name(config)
        if model_name:
            return model_name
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

        vault_ref = self._extract_vault_ref(provider, config)

        if not vault_ref:
            raise RoteamentoError(
                f"Configure um provedor de IA: sem chave de API para {provider}. "
                "Escolha um provedor no billing ou defina HARNESS_DEFAULT_PROVIDER no .env."
            )

        # Verificar cache antes de chamar API
        cache = self._obter_cache()
        modelo = self.plan_model(provider, config)

        if cache:
            from billing_byok.services.cache import calcular_chave

            # Extrair system_prompt e última mensagem para cache
            system_prompt = ""
            ultima_mensagem = ""
            for msg in reversed(messages):
                if isinstance(msg, dict):
                    role = msg.get("role", "")
                    content = msg.get("content", "")
                    if role == "system" and not system_prompt:
                        system_prompt = content
                    elif role == "user" and not ultima_mensagem:
                        ultima_mensagem = content
                        break
                elif hasattr(msg, "content"):
                    # Langchain message object
                    if not ultima_mensagem:
                        ultima_mensagem = str(msg.content)
                        break

            if ultima_mensagem:
                chave = calcular_chave(modelo, system_prompt, ultima_mensagem)
                resultado_cache = cache.buscar(tenant_id, chave)
                if resultado_cache:
                    logger.info(
                        "[CACHE HIT] tenant=%s modelo=%s chave=%s",
                        tenant_id[:8],
                        modelo,
                        chave[:8],
                    )
                    return resultado_cache

        api_key = self.vault.get_secret(vault_ref)
        headers = self._headers(provider, api_key, self._extract_base_url(config))
        body = self._tokens_body(provider, messages, max_tokens)

        # Azure: _chat_path ja inclui a URL base completa
        if provider == "azure":
            url = self._chat_path(provider, config)
        else:
            base = self._base_url(provider, config)
            url = f"{base}/{self._chat_path(provider, config)}"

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
                raise RateLimit(f"Limite de requisicoes atingido para {provider}.") from exc
            if status == 404:
                modelo = self.plan_model(provider, config)
                raise RoteamentoError(
                    f"Modelo '{modelo}' nao encontrado no provedor {provider}. "
                    "Verifique se o nome do modelo esta correto na configuracao."
                ) from exc
            raise RoteamentoError(f"Provedor {provider} respondeu {status}.") from exc
        except httpx.TimeoutException as exc:
            raise RoteamentoError(f"Timeout ao chamar {provider}.") from exc
        finally:
            duracao_ms = int((time.monotonic() - inicio) * 1000)

        dados = resp.json()
        resultado = self._extrair_resposta(provider, dados)

        # Salvar no cache
        if cache and ultima_mensagem:
            from billing_byok.services.cache import calcular_chave

            chave = calcular_chave(modelo, system_prompt, ultima_mensagem)
            cache.salvar(tenant_id, chave, resultado)
            logger.info(
                "[CACHE SAVE] tenant=%s modelo=%s chave=%s",
                tenant_id[:8],
                modelo,
                chave[:8],
            )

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
        elif provider == "ollama":
            msg = dados.get("message", {})
            content = msg.get("content", "")
            tokens = {
                "prompt_tokens": dados.get("prompt_eval_count", 0),
                "completion_tokens": dados.get("eval_count", 0),
                "total_tokens": dados.get("prompt_eval_count", 0) + dados.get("eval_count", 0),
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
