"""Fábrica de chat models LangChain por tenant/agente.

Espelha a resolução de provedor do ``RoteadorLLM`` (BYOK ou plataforma),
mas devolve um modelo LangChain capaz de ``bind_tools`` — pré-requisito do
``react_loop`` real com ToolNode. A chave é injetada no cliente HTTP,
nunca exposta ao agente.
"""

from __future__ import annotations

import logging

from billing_byok.models import TenantByokConfig, TenantModelConfig
from billing_byok.services.roteador import PROVEDORES_BYOK, RoteadorLLM, RoteamentoError
from billing_byok.services.vault import obter_adaptador_vault

logger = logging.getLogger(__name__)


def _extract_vault_ref(provider, config):
    if config is None:
        return None
    if isinstance(config, TenantModelConfig):
        return config.api_key_vault_ref or None
    if isinstance(config, TenantByokConfig):
        if provider in PROVEDORES_BYOK:
            return config.byok_api_key_vault_ref or None
        return config.platform_api_key_vault_ref or None
    return None


def _extract_model_name(config):
    if config is None:
        return None
    if isinstance(config, TenantModelConfig):
        return config.model_name or None
    if isinstance(config, TenantByokConfig):
        return config.byok_model_name or None
    return None


def _extract_base_url(config):
    if config is None:
        return None
    if isinstance(config, TenantModelConfig):
        return config.api_base_url or None
    if isinstance(config, TenantByokConfig):
        return config.byok_api_base_url or None
    return None


def construir_chat_model(tenant_id: str, *, tools=None):
    """Constrói o chat model LangChain do tenant, opcionalmente com tools.

    Raises:
        RoteamentoError: tenant sem plano, sem chave ou provedor inválido.
    """
    roteador = RoteadorLLM()
    provider, config = roteador.resolver_provedor(tenant_id)
    if provider is None:
        raise RoteamentoError("Tenant sem plano/configuração de provedor.")

    vault_ref = _extract_vault_ref(provider, config)
    if not vault_ref:
        raise RoteamentoError(f"Sem chave de API configurada para {provider}.")

    api_key = obter_adaptador_vault().get_secret(vault_ref)
    model = _por_provedor(provider, config, api_key)
    if tools:
        model = model.bind_tools(tools)
    return model


def _por_provedor(provider, config, api_key):
    modelo = _extract_model_name(config)
    custom_url = _extract_base_url(config)

    if provider == "anthropic":
        from langchain_anthropic import ChatAnthropic

        return ChatAnthropic(model=modelo or "claude-3-5-haiku-latest", api_key=api_key)

    if provider == "bedrock":
        from langchain_aws import ChatBedrock

        return ChatBedrock(model=modelo or "anthropic.claude-3-5-haiku-20241022-v1:0", credentials_token=api_key)

    from langchain_openai import ChatOpenAI

    base_url = None
    if provider == "deepseek":
        base_url = custom_url or "https://api.deepseek.com"
    elif provider == "ollama":
        base_url = (custom_url or "http://localhost:11434") + "/v1"
        api_key = "ollama"
    elif provider == "azure":
        base_url = (custom_url or "").rstrip("/")
        base_url = f"{base_url}/openai/deployments/{modelo}" if base_url else None
    elif provider == "groq":
        base_url = custom_url or "https://api.groq.com/openai"
    elif provider == "nvidia":
        base_url = custom_url or "https://integrate.api.nvidia.com/v1"
    elif provider == "grok":
        base_url = custom_url or "https://api.x.ai/v1"
    elif provider == "openrouter":
        base_url = custom_url or "https://openrouter.ai/api/v1"
    elif provider == "together":
        base_url = custom_url or "https://api.together.xyz/v1"
    elif provider == "fireworks":
        base_url = custom_url or "https://api.fireworks.ai/inference/v1"
    elif provider == "perplexity":
        base_url = custom_url or "https://api.perplexity.ai"
    elif provider == "deepinfra":
        base_url = custom_url or "https://api.deepinfra.com/v1/openai"
    elif provider == "alibaba":
        base_url = custom_url or "https://dashscope-intl.aliyuncs.com/compatible-mode"
    elif provider == "maritaca":
        base_url = custom_url or "https://chat.maritaca.ai/api"
    elif provider == "google":
        base_url = custom_url or "https://generativelanguage.googleapis.com/v1beta/openai"

    return ChatOpenAI(
        model=modelo,
        api_key=api_key,
        base_url=base_url,
        temperature=0,
        max_retries=1,
        timeout=60,
    )
