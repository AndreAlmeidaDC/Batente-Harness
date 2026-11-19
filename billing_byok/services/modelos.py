# TRACE: 008-alta-coesao-baixo-acoplamento | Serviço de modelos: fábrica de chat models LangChain por tenant/agente. | sha256:12f84981
"""Serviço de modelos: fábrica de chat models LangChain por tenant/agente.

Cada tenant pode ter vários modelos configurados (`TenantModelConfig`) e
cada agente usa um específico (`AgentTemplate.model_config`). As chaves são
injetadas apenas na camada de transporte via Vault, nunca expostas ao
agente nem persistidas em claro.
"""

from __future__ import annotations

import logging

from agente_runtime.especificacao.spec import ModeloEspec
from billing_byok.models import TenantByokConfig, TenantModelConfig
from billing_byok.services.roteador import PROVEDORES_BYOK, RoteadorLLM
from billing_byok.services.vault import obter_adaptador_vault

logger = logging.getLogger(__name__)


class ModeloNaoConfigurado(Exception):
    """Nenhum modelo resolvível para o agente/tenant."""


class ServicoDeModelos:
    """Resolve e cria o chat model LangChain de um agente."""

    def __init__(self, vault=None):
        self.vault = vault or obter_adaptador_vault()
        self.roteador = RoteadorLLM()

    def criar_modelo(
        self,
        provider: str,
        model_name: str,
        api_key: str,
        base_url: str | None = None,
        temperature: float = 0,
        max_tokens: int = 4096,
        timeout_s: int = 60,
    ):
        """Instancia o chat model do provedor com a chave injetada."""
        if provider == "anthropic":
            from langchain_anthropic import ChatAnthropic

            return ChatAnthropic(
                model=model_name,
                api_key=api_key,
                temperature=temperature,
                max_tokens=max_tokens,
                timeout=timeout_s,
            )
        if provider == "azure":
            from langchain_openai import AzureChatOpenAI

            return AzureChatOpenAI(
                model=model_name,
                api_key=api_key,
                azure_endpoint=base_url or "https://api.openai.com",
                temperature=temperature,
                max_tokens=max_tokens,
                timeout=timeout_s,
            )
        if provider == "bedrock":
            from langchain_aws import ChatBedrock

            return ChatBedrock(
                model=model_name,
                credentials_token=api_key,
            )
        # openai, deepseek, ollama, google, alibaba, maritaca são compatíveis com a API da OpenAI
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(
            model=model_name,
            api_key=api_key,
            base_url=base_url or None,
            temperature=temperature,
            max_tokens=max_tokens,
            timeout=timeout_s,
        )

    def modelo_da_espec(self, spec_modelo: ModeloEspec, tenant_id: str):
        """Cria o chat model a partir de um `ModeloEspec` da AgentSpec."""
        vault_ref = self._vault_ref_por_provider(
            tenant_id, spec_modelo.provider, spec_modelo.api_base_url
        )
        api_key = self._obter_api_key_ou_banco(vault_ref, spec_modelo.provider, tenant_id)
        return self.criar_modelo(
            spec_modelo.provider,
            spec_modelo.model_name,
            api_key,
            base_url=spec_modelo.api_base_url or None,
        )

    def modelo_do_agente(self, agent_template):
        """Retorna o chat model do agente (via `model_config`) ou o padrão do tenant."""
        if agent_template.model_config_id:
            config = TenantModelConfig.objects.select_related("tenant").get(
                pk=agent_template.model_config_id
            )
            api_key = self._obter_chave_model_config(config)
            return self.criar_modelo(
                config.provider,
                config.model_name,
                api_key,
                base_url=config.api_base_url or None,
            )
        return self._modelo_padrao_do_tenant(agent_template.department.tenant_id)

    def _modelo_padrao_do_tenant(self, tenant_id: str):
        """Fallback: modelo padrão do tenant resolvido pelo RoteadorLLM."""
        provider, config = self.roteador.resolver_provedor(tenant_id)
        if provider is None or config is None:
            raise ModeloNaoConfigurado(f"Tenant {tenant_id} sem plano/configuração de provedor.")
        vault_ref = RoteadorLLM._extract_vault_ref(provider, config)
        model_name = RoteadorLLM._extract_model_name(config) or self.roteador.plan_model(
            provider, config
        )
        base_url = RoteadorLLM._extract_base_url(config)
        api_key = self._obter_chave_ou_banco(vault_ref, config, provider)
        if not api_key:
            raise ModeloNaoConfigurado(
                f"Configure um provedor de IA: sem chave de API para {provider}."
            )
        return self.criar_modelo(provider, model_name, api_key, base_url=base_url)

    def _obter_api_key_ou_banco(self, vault_ref: str | None, provider: str, tenant_id: str) -> str:
        """Obtém a chave de API: Vault primeiro, banco cifrado como fallback."""
        if vault_ref and self.vault is not None:
            return self.vault.get_secret(vault_ref)
        # Sem Vault ou sem vault_ref: ler do banco cifrado
        config = TenantByokConfig.objects.select_related("tenant").get(tenant_id=tenant_id)
        return self._chave_cifrada_banco_config(config, provider)

    def _obter_chave_model_config(self, config: TenantModelConfig) -> str:
        """Obtém a chave de um TenantModelConfig: Vault primeiro, banco como fallback."""
        if config.api_key_vault_ref and self.vault is not None:
            return self.vault.get_secret(config.api_key_vault_ref)
        if config.api_key_cifrada:
            from billing_byok.services.criptografia import decifrar

            return decifrar(config.api_key_cifrada)
        raise ModeloNaoConfigurado(
            f"Configure um provedor de IA: sem chave de API para {config.provider}."
        )

    def _obter_chave_ou_banco(self, vault_ref: str | None, config, provider: str) -> str:
        """Obtém a chave: Vault primeiro, banco cifrado como fallback."""
        if vault_ref and self.vault is not None:
            return self.vault.get_secret(vault_ref)
        return self._chave_cifrada_banco_config(config, provider)

    def _chave_cifrada_banco_config(self, config, provider: str) -> str:
        """Lê a chave cifrada do banco de um config (TenantModelConfig ou TenantByokConfig)."""
        from billing_byok.services.criptografia import decifrar

        if isinstance(config, TenantModelConfig):
            if config.api_key_cifrada:
                return decifrar(config.api_key_cifrada)
        if isinstance(config, TenantByokConfig):
            if (
                config.byok_enabled
                and config.byok_provider == provider
                and config.byok_api_key_cifrada
            ):
                return decifrar(config.byok_api_key_cifrada)
            if config.platform_api_key_cifrada:
                return decifrar(config.platform_api_key_cifrada)
        return None
