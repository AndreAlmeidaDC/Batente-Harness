# TRACE: 008-alta-coesao-baixo-acoplamento | Factory de chat models (BYOK) | sha256:bcdd0a7a
"""Fábrica de chat models LangChain por tenant/agente.

Espelha a resolução de provedor do ``RoteadorLLM`` (BYOK ou plataforma),
mas devolve um modelo LangChain capaz de ``bind_tools`` — pré-requisito do
``react_loop`` real com ToolNode. A chave é injetada no cliente HTTP,
nunca exposta ao agente.
"""

from __future__ import annotations

import inspect
import logging

from billing_byok.models import TenantByokConfig, TenantModelConfig
from billing_byok.services.roteador import (
    _PROVIDER_ENV_KEY,
    RoteadorLLM,
    RoteamentoError,
    extrair_vault_ref,
)
from billing_byok.services.vault import obter_adaptador_vault

logger = logging.getLogger(__name__)

# Base URL → provedor (inverso do _por_provedor) para identificar a origem
# de uma resposta quando o response_metadata não traz "provider" (T146).
_PROVEDORES_POR_TRECHO_BASE_URL = (
    ("api.deepseek.com", "deepseek"),
    ("localhost:11434", "ollama"),
    ("api.groq.com", "groq"),
    ("integrate.api.nvidia.com", "nvidia"),
    ("api.x.ai", "grok"),
    ("openrouter.ai", "openrouter"),
    ("api.together.xyz", "together"),
    ("fireworks.ai", "fireworks"),
    ("api.perplexity.ai", "perplexity"),
    ("api.deepinfra.com", "deepinfra"),
    ("dashscope", "alibaba"),
    ("chat.maritaca.ai", "maritaca"),
    ("generativelanguage.googleapis.com", "google"),
    ("azure", "azure"),
    ("amazonaws.com", "bedrock"),
)


def provider_do_modelo(modelo) -> str:
    """Identifica o provedor de um chat model instanciado (T146).

    O ``response_metadata`` de várias libs não traz ``provider``; sem ele
    o pricing e o agrupamento do dashboard cairiam em "unknown". Usa a
    classe do model e a base URL quando disponíveis.

    Args:
        modelo: instância de chat model LangChain (ou ``RunnableBinding``).

    Returns:
        ID do provedor (ex.: ``openai``) ou ``unknown``.
    """
    alvo = getattr(modelo, "bound", modelo)  # RunnableBinding → modelo real
    nome_classe = type(alvo).__name__
    if nome_classe == "ChatAnthropic":
        return "anthropic"
    if nome_classe == "ChatBedrock":
        return "bedrock"
    if nome_classe == "AzureChatOpenAI":
        return "azure"
    base_url = str(
        getattr(alvo, "openai_api_base", None) or getattr(alvo, "base_url", None) or ""
    ).lower()
    if base_url:
        for trecho, provedor in _PROVEDORES_POR_TRECHO_BASE_URL:
            if trecho in base_url:
                return provedor
        return "openai"
    if nome_classe == "ChatOpenAI":
        return "openai"
    return "unknown"


def _extract_vault_ref(provider, config):
    """Encaminha para a fonte unica ``roteador.extrair_vault_ref`` (item 4)."""
    return extrair_vault_ref(provider, config)


def _obter_chave_da_config(provider: str, vault_ref: str | None, config=None) -> str:
    """Obtém a chave de API para o provedor.

    Ordem: Vault (se houver ref), chave cifrada no banco do tenant,
    variável de ambiente. Espelha ``RoteadorLLM._obter_api_key``, mas usa
    a referência local de ``obter_adaptador_vault`` para monkeypatch nos
    testes.
    """
    import os

    # 1. Tentar Vault (se houver referência)
    if vault_ref:
        try:
            vault = obter_adaptador_vault()
            if vault is not None:
                return vault.get_secret(vault_ref)
        except Exception:  # noqa: BLE001
            pass  # Vault indisponível: cai para banco/.env

    # 2. Chave cifrada no banco do tenant
    chave_banco = _chave_cifrada_banco(config, provider)
    if chave_banco:
        return chave_banco

    # 3. Variável de ambiente específica do provedor
    env_var = _PROVIDER_ENV_KEY.get(provider)
    if env_var:
        chave = os.environ.get(env_var)
        if chave:
            return chave

    # 4. Sem chave disponível
    raise RoteamentoError(
        f"Configure um provedor de IA: sem chave de API para {provider}. "
        "Defina a variável de ambiente ou configure o Vault."
    )


def _chave_cifrada_banco(config, provider: str) -> str | None:
    """Lê a chave cifrada do banco do tenant (TenantModelConfig/BYOK)."""
    from billing_byok.services.criptografia import decifrar

    if config is None:
        return None
    if isinstance(config, TenantModelConfig):
        if config.api_key_cifrada:
            return decifrar(config.api_key_cifrada)
        return None
    if isinstance(config, TenantByokConfig):
        if config.byok_enabled and config.byok_provider == provider and config.byok_api_key_cifrada:
            return decifrar(config.byok_api_key_cifrada)
        if config.platform_api_key_cifrada:
            return decifrar(config.platform_api_key_cifrada)
        return None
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


def construir_chat_model(tenant_id: str, *, tools=None, agent_template_id: str | None = None):
    """Constrói o chat model LangChain, opcionalmente com tools.

    Prioridade de modelo (T145):
      1. ``AgentTemplate.model_config`` do agente em execução (se apontar
         um ``TenantModelConfig`` do **mesmo tenant**);
      2. modelo padrão do tenant resolvido pelo ``RoteadorLLM`` (BYOK ou
         plataforma).

    Os hiperparâmetros do agente (temperature, top_p, top_k, max_tokens,
    frequency/presence penalty) são aplicados ao modelo construído,
    independentemente de o modelo vir do template ou do tenant — cada
    agente chama o LLM com a sua própria amostragem.

    Args:
        tenant_id: tenant em execução (UUID str).
        tools: ferramentas a vincular via ``bind_tools`` (react loop).
        agent_template_id: template do agente da sessão, quando conhecido.

    Raises:
        RoteamentoError: tenant sem plano, sem chave ou provedor inválido.
    """
    hiperparams = hiperparametros_do_template(agent_template_id, tenant_id)
    modelo_agente = _modelo_do_template(agent_template_id, tenant_id)
    if modelo_agente is not None:
        modelo_agente = _aplicar_hiperparametros(modelo_agente, hiperparams)
        if tools:
            return modelo_agente.bind_tools(tools)
        return modelo_agente

    roteador = RoteadorLLM()
    provider, config = roteador.resolver_provedor(tenant_id)
    if provider is None:
        raise RoteamentoError("Tenant sem plano/configuração de provedor.")

    vault_ref = _extract_vault_ref(provider, config)
    api_key = _obter_chave_da_config(provider, vault_ref, config)
    model = _aplicar_hiperparametros(_por_provedor(provider, config, api_key), hiperparams)
    if tools:
        model = model.bind_tools(tools)
    return model


def hiperparametros_do_template(agent_template_id: str | None, tenant_id: str) -> dict | None:
    """Lê os hiperparâmetros de amostragem do ``AgentTemplate`` do tenant.

    Args:
        agent_template_id: UUID (str) do template, quando conhecido.
        tenant_id: tenant em execução (restringe a leitura ao tenant).

    Returns:
        Dict com ``temperature``, ``top_p``, ``top_k``, ``max_tokens``,
        ``frequency_penalty`` e ``presence_penalty``, ou ``None`` quando o
        template não existe/não pertence ao tenant (sem hiperparâmetros
        próprios: o modelo fica com o comportamento padrão).
    """
    if not agent_template_id:
        return None

    from agente_runtime.models import AgentTemplate

    template = AgentTemplate.objects.filter(
        pk=agent_template_id,
        department__tenant_id=tenant_id,
    ).first()
    if template is None:
        return None
    return template.hiperparametros


def _aplicar_hiperparametros(modelo, hiperparams: dict | None):
    """Aplica os hiperparâmetros do agente a uma instância de chat model.

    A aplicação é feita por ``model_copy`` (Pydantic) sobre a instância:
    só são repassados os parâmetros que a classe do modelo aceita (ex.:
    ``top_k`` existe no Anthropic, não no OpenAI), evitando erro de
    validação por parâmetro desconhecido.

    Args:
        modelo: chat model LangChain (ou ``RunnableBinding``).
        hiperparams: dict de hiperparâmetros ou ``None`` (sem alteração).

    Returns:
        O modelo com a amostragem aplicada (ou o original, sem mudanças).
    """
    if not hiperparams:
        return modelo

    alvo = getattr(modelo, "bound", modelo)
    # Pydantic v2 expõe os campos em ``model_fields``; a assinatura de
    # __init__ dos modelos LangChain é gerada dinamicamente e não é
    # confiável via ``inspect.signature``.
    campos_modelo = getattr(alvo, "model_fields", None)
    if campos_modelo is not None:
        aceitos = set(campos_modelo)
    else:
        try:
            aceitos = set(inspect.signature(type(alvo).__init__).parameters)
        except (TypeError, ValueError):  # pragma: sem cobertura — classe sem assinatura
            return modelo

    candidatos = {
        "temperature": "temperature",
        "top_p": "top_p",
        "top_k": "top_k",
        "max_tokens": "max_tokens",
        "frequency_penalty": "frequency_penalty",
        "presence_penalty": "presence_penalty",
    }
    kwargs = {
        nome: hiperparams[chave]
        for chave, nome in candidatos.items()
        if chave in hiperparams and hiperparams[chave] is not None and nome in aceitos
    }
    if not kwargs:
        return modelo

    try:
        return alvo.model_copy(update=kwargs)
    except AttributeError:
        try:
            # Compatibilidade com Pydantic v1 / langchain legado.
            return alvo.copy(update=kwargs)
        except Exception:  # noqa: BLE001
            logger.debug("Não foi possível aplicar hiperparâmetros; usando padrão do modelo.")
            return modelo
    except Exception:  # noqa: BLE001 — melhor esforço: sem aplicar a amostragem
        logger.debug("Não foi possível aplicar hiperparâmetros ao modelo; usando padrão.")
        return modelo


def _modelo_do_template(agent_template_id: str | None, tenant_id: str):
    """Modelo do ``AgentTemplate.model_config`` restrito ao próprio tenant.

    Returns:
        Instância de chat model ou ``None`` quando o template não tem
        modelo próprio (fallback para o padrão do tenant).
    """
    if not agent_template_id:
        return None

    from agente_runtime.models import AgentTemplate

    template = (
        AgentTemplate.objects.filter(
            pk=agent_template_id,
            department__tenant_id=tenant_id,
            model_config__tenant_id=tenant_id,
        )
        .select_related("model_config")
        .first()
    )
    if template is None or template.model_config_id is None:
        return None

    config = template.model_config
    vault_ref = config.api_key_vault_ref or None
    api_key = _obter_chave_da_config(config.provider, vault_ref, config)
    return _por_provedor(config.provider, config, api_key)


def _por_provedor(provider, config, api_key):
    modelo = _extract_model_name(config)
    custom_url = _extract_base_url(config)

    if provider == "anthropic":
        from langchain_anthropic import ChatAnthropic

        return ChatAnthropic(model=modelo or "claude-3-5-haiku-latest", api_key=api_key)

    if provider == "bedrock":
        from langchain_aws import ChatBedrock

        return ChatBedrock(
            model=modelo or "anthropic.claude-3-5-haiku-20241022-v1:0", credentials_token=api_key
        )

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
        base_url = custom_url or "https://api.groq.com/openai/v1"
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
