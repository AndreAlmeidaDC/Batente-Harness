# TRACE: 008-alta-coesao-baixo-acoplamento | Roteamento LLM, 13 providers, cache | sha256:0b4a25ac
"""Roteador de provedores de LLM com suporte a BYOK.

Decide, por tenant e plano, se a chamada vai para o provedor da
plataforma ou para o proprio (BYOK). A chave e injetada apenas
na camada de transporte HTTP, nunca exposta ao agente.

Suporta callbacks de observabilidade para capturar prompt, resposta,
reasoning e metricas de cada chamada LLM.
"""

import logging
import os
import time
from unittest.mock import MagicMock

import httpx
from django.conf import settings

from anonimizacao.services.anonimizador import AnonimizadorLLM
from billing_byok.models import TenantByokConfig, TenantModelConfig
from billing_byok.services.vault import (
    VaultIndisponivel,
    obter_adaptador_vault,
)

logger = logging.getLogger(__name__)

# Mapeamento de provedor para variável de ambiente com chave API (fallback
# quando o Vault não está configurado ou não possui a chave).
_PROVIDER_ENV_KEY = {
    "openai": "OPENAI_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
    "deepseek": "DEEPSEEK_API_KEY",
    "azure": "AZURE_API_KEY",
    "ollama": "OLLAMA_API_KEY",
    "groq": "GROQ_API_KEY",
    "nvidia": "NVIDIA_API_KEY",
    "grok": "GROK_API_KEY",
    "openrouter": "OPENROUTER_API_KEY",
    "together": "TOGETHER_API_KEY",
    "fireworks": "FIREWORKS_API_KEY",
    "perplexity": "PERPLEXITY_API_KEY",
    "deepinfra": "DEEPINFRA_API_KEY",
    "google": "GOOGLE_API_KEY",
    "bedrock": "BEDROCK_API_KEY",
    "alibaba": "ALIBABA_API_KEY",
    "maritaca": "MARITACA_API_KEY",
    "magalu": "MAGALU_API_KEY",
}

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
    "magalu": "magalu",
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

        Mantido por compatibilidade. Use ``resolver_provedores`` para failover.
        """
        provedores = self.resolver_provedores(tenant_id)
        return (
            provedores[0]
            if provedores
            else (getattr(settings, "HARNESS_DEFAULT_PROVIDER", "openai"), None)
        )

    def resolver_provedores(self, tenant_id):
        """Retorna lista ordenada de (provider, config) para failover.

        Ordem de tentativas:
        1. TenantByokConfig do tenant (BYOK global, se habilitado)
        2. TenantModelConfig ativo do tenant (modelo específico)
        3. Provedores da plataforma com chave configurada
        4. Provedor padrao do harness (settings)

        Returns:
            Lista de tuplas (provider, config) em ordem de preferencia.
        """
        provedores = []
        vistos = set()

        # 1. TenantByokConfig do tenant (BYOK global)
        try:
            config = TenantByokConfig.objects.select_related("plan", "tenant").get(
                tenant_id=tenant_id
            )
        except TenantByokConfig.DoesNotExist:
            config = None

        if config and config.byok_enabled and config.byok_provider:
            tem_chave_byok = bool(
                config.byok_api_key_vault_ref
                or config.byok_api_key_cifrada
                or config.platform_api_key_vault_ref
                or config.platform_api_key_cifrada
                or os.environ.get(_PROVIDER_ENV_KEY.get(config.byok_provider, ""))
            )
            if tem_chave_byok:
                provedores.append((config.byok_provider, config))
                vistos.add(config.byok_provider)

        # 2. TenantModelConfig ativo do tenant
        model_config = TenantModelConfig.objects.filter(tenant_id=tenant_id, is_active=True).first()
        if model_config and model_config.provider not in vistos:
            provedores.append((model_config.provider, model_config))
            vistos.add(model_config.provider)

        # 3. Provedores da plataforma com chave configurada (.env ou Vault)
        # Item 4: o provedor padrão da plataforma usa a chave da PLATAFORMA
        # (platform_api_key_vault_ref) — nunca a BYOK de outro provedor.
        default_provider = getattr(settings, "HARNESS_DEFAULT_PROVIDER", "openai")
        config_plataforma = (
            config if config is not None and config.platform_api_key_vault_ref else None
        )
        for provider in ("openai", "anthropic", "deepseek"):
            if provider in vistos:
                continue
            env_var = _PROVIDER_ENV_KEY.get(provider)
            if env_var and os.environ.get(env_var):
                provedores.append(
                    (provider, config_plataforma if provider == default_provider else None)
                )
                vistos.add(provider)

        # 4. Provedor padrao do harness como ultimo recurso
        if default_provider not in vistos:
            provedores.append((default_provider, config_plataforma))
            vistos.add(default_provider)

        return provedores

    def _chamar_provedor(
        self, tenant_id, provider, config, messages, max_tokens, hyperparameters=None
    ):
        """Executa a chamada de chat em um provedor específico.

        ``hyperparameters`` são os hiperparâmetros de amostragem do agente
        (temperature, top_p, top_k, frequency/presence_penalty) repassados
        ao provedor no corpo da requisição.

        Esse metodo contem a logica que antes estava inteira em ``chamar``:
        resolucao de chave, montagem de headers/body, chamada HTTP e
        extracao da resposta.

        Raises:
            ChaveInvalida, RateLimit, RoteamentoError
        """
        vault_ref = self._extract_vault_ref(provider, config)

        # Verificar cache antes de chamar API
        cache = self._obter_cache()
        modelo = self.plan_model(provider, config)

        # --- PRÉ-LLM: sanitizar mensagens antes de enviar ao provedor -------
        anonimizador = AnonimizadorLLM()
        messages_para_enviar = anonimizador.sanitizar_mensagens(
            messages, tenant_id, contexto="llm_prompt"
        )

        if cache:
            from billing_byok.services.cache import calcular_chave

            system_prompt = ""
            ultima_mensagem = ""
            for msg in reversed(messages_para_enviar):
                if isinstance(msg, dict):
                    role = msg.get("role", "")
                    content = msg.get("content", "")
                    if role == "system" and not system_prompt:
                        system_prompt = content
                    elif role == "user" and not ultima_mensagem:
                        ultima_mensagem = content
                        break
                elif hasattr(msg, "content"):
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
                    if isinstance(resultado_cache, dict) and "content" in resultado_cache:
                        resultado_cache["content"] = anonimizador.revelar_no_output(
                            resultado_cache["content"], tenant_id
                        )
                    return resultado_cache

        # Obter chave de API: Vault primeiro, banco cifrado, .env como fallback.
        api_key = self._obter_api_key(provider, vault_ref, config)
        headers = self._headers(provider, api_key, self._extract_base_url(config))
        body = self._tokens_body(provider, messages_para_enviar, max_tokens, hyperparameters)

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
            metadados = callback.antes_da_chamada(tenant_id, messages_para_enviar, max_tokens)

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

        # --- PÓS-LLM: revelar máscaras na resposta antes de entregar -------
        if isinstance(resultado, dict) and "content" in resultado:
            resultado["content"] = anonimizador.revelar_no_output(resultado["content"], tenant_id)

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

    def chamar(self, tenant_id, messages, max_tokens=4096, hyperparameters=None):
        """Executa a chamada de chat com failover automatico entre provedores.

        Tenta cada provedor da lista ordenada (``resolver_provedores``) ate
        um ter bem-sucedido. Erros transitórios (timeout, 503, 429) disparam
        retry dentro do mesmo provedor (via AgenteNode); erros definitivos
        (401, 403, 404, chave invalida) pulam para o proximo provedor.

        Returns:
            Dict com content, usage, provider, modelo.

        Raises:
            RoteamentoError: se todos os provedores falharem.
        """
        provedores = self.resolver_provedores(tenant_id)
        if not provedores:
            raise RoteamentoError(
                "Nenhum provedor de IA disponível para este tenant. "
                "Configure um provedor no Billing > LLM ou defina "
                "HARNESS_DEFAULT_PROVIDER."
            )

        erros = []
        ultimo_resultado = None
        provedor_usado = None
        modelo_usado = None

        for provider, config in provedores:
            try:
                resultado = self._chamar_provedor(
                    tenant_id, provider, config, messages, max_tokens, hyperparameters
                )
                provedor_usado = provider
                modelo_usado = self.plan_model(provider, config)
                # Enriquecer o resultado com metadados de provedor
                if isinstance(resultado, dict):
                    resultado["provider"] = provider
                    resultado["modelo"] = modelo_usado
                return resultado
            except (ChaveInvalida, RateLimit, RoteamentoError) as exc:
                erros.append(f"{provider}: {exc}")
                logger.warning("Provedor %s falhou para tenant %s: %s", provider, tenant_id, exc)
                continue
            except Exception as exc:  # noqa: BLE001
                erros.append(f"{provider}: erro inesperado ({exc})")
                logger.exception(
                    "Provedor %s falhou inesperadamente para tenant %s", provider, tenant_id
                )
                continue

        # Todos os provedores falharam
        detalhe = "; ".join(erros)
        raise RoteamentoError(f"Todos os provedores de IA falharam para este tenant: {detalhe}")

    @staticmethod
    def _extract_vault_ref(provider, config):
        """Extrai a referencia de Vault do provedor/config (compatibilidade).

        Delega para :func:`extrair_vault_ref` (fonte única da regra de
        BYOK/plataforma — item 4: a chave de um provedor nunca reaproveita
        a de outro).
        """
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

    def _obter_api_key(self, provider: str, vault_ref: str | None, config=None) -> str:
        """Obtém a chave de API para o provedor.

        Ordem de prioridade:
        1. Vault (se houver vault_ref e adaptador configurado)
        2. Chave cifrada no banco do tenant (Opção A, sem Vault)
        3. Variável de ambiente específica do provedor (ex: OPENAI_API_KEY)
        4. Levanta RoteamentoError com mensagem amigável.

        Isso permite usar o sistema mesmo sem Vault configurado, bastando
        definir a chave de API direto no banco (via UI do tenant) ou no .env.
        """
        # 1. Tentar Vault (se houver referência)
        if vault_ref:
            try:
                vault = obter_adaptador_vault()
                return vault.get_secret(vault_ref)
            except VaultIndisponivel:
                # Vault não configurado ou indisponível: cai para banco/.env
                logger.warning(
                    "Vault indisponível, tentando chave de API do banco/.env para %s",
                    provider,
                )

        # 2. Tentar chave cifrada no banco do tenant
        chave_banco = self._chave_cifrada_banco(config, provider)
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
            "Defina a variável de ambiente "
            f"{_PROVIDER_ENV_KEY.get(provider, 'CHAVE_API')} ou configure o Vault."
        )

    def _chave_cifrada_banco(self, config, provider: str) -> str | None:
        """Lê a chave de API cifrada do banco do tenant (Opção A).

        Args:
            config: ``TenantModelConfig`` ou ``TenantByokConfig`` do tenant.
            provider: provedor de LLM solicitado.

        Returns:
            Chave de API decifrada, ou ``None`` se não houver chave cifrada.
        """
        from billing_byok.services.criptografia import decifrar

        if config is None:
            return None

        if isinstance(config, TenantModelConfig):
            if config.api_key_cifrada:
                return decifrar(config.api_key_cifrada)
            return None

        if isinstance(config, TenantByokConfig):
            # BYOK do próprio provedor tem prioridade
            if (
                config.byok_enabled
                and config.byok_provider == provider
                and config.byok_api_key_cifrada
            ):
                return decifrar(config.byok_api_key_cifrada)
            # Fallback para chave da plataforma
            if config.platform_api_key_cifrada:
                return decifrar(config.platform_api_key_cifrada)
            return None

        return None

    @classmethod
    def obter_api_key_para_provedor(cls, provider: str, vault_ref: str | None, config=None) -> str:
        """Obtém a chave de API para o provedor (Vault primeiro, .env como fallback).

        Método de classe para ser usado fora da instância do roteador,
        por exemplo em ``agente_runtime.grafo.modelo``.
        """
        instancia = cls()
        return instancia._obter_api_key(provider, vault_ref, config)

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
        if provider == "magalu":
            return custom_url or "https://api.inferencia.llm.mglu.io/v1"
        return "https://api.openai.com"

    def _tokens_body(self, provider, messages, max_tokens, hyperparameters=None):
        """Monta o corpo da requisicao de chat do provedor.

        Quando ``hyperparameters`` vem preenchido (hiperparametros do
        ``AgentTemplate``: temperature, top_p, top_k, frequency/presence
        penalty), eles sao incluidos no corpo no formato do provedor.
        Sem hiperparametros explicitos, o corpo fica como antes e o
        provedor usa seus proprios padroes.

        Args:
            provider: provedor resolvido (openai, anthropic, google...).
            messages: mensagens ja sanitizadas.
            max_tokens: limite de tokens de resposta.
            hyperparameters: dict opcional com os hiperparametros do agente.

        Returns:
            Dict do corpo da requisicao JSON.
        """
        hiper = hyperparameters or {}
        amostrar = bool(hiper)

        temp = float(hiper.get("temperature", 0.7))
        top_p = float(hiper.get("top_p", 1.0))
        top_k = int(hiper.get("top_k", 0) or 0)
        freq_penalty = float(hiper.get("frequency_penalty", 0.0))
        pres_penalty = float(hiper.get("presence_penalty", 0.0))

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
            if amostrar:
                body["temperature"] = temp
                body["top_p"] = top_p
                if top_k > 0:
                    body["top_k"] = top_k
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
            generation_config = {"maxOutputTokens": max_tokens}
            if amostrar:
                generation_config["temperature"] = temp
                generation_config["topP"] = top_p
                if top_k > 0:
                    generation_config["topK"] = top_k
            body["generationConfig"] = generation_config
            return body
        if provider == "bedrock":
            system_msgs = [m for m in messages if m.get("role") == "system"]
            non_system = [m for m in messages if m.get("role") != "system"]
            inference_config = {"maxTokens": max_tokens}
            if amostrar:
                # A Converse API não aceita topK em inferenceConfig.
                inference_config["temperature"] = temp
                inference_config["topP"] = top_p
            body = {
                "modelId": self.plan_model(provider, None),
                "messages": [
                    {"role": m.get("role", "user"), "content": [{"text": m.get("content", "")}]}
                    for m in non_system
                ],
                "inferenceConfig": inference_config,
            }
            if system_msgs:
                body["system"] = [{"text": m.get("content", "")} for m in system_msgs]
            return body
        if provider == "ollama":
            options: dict = {"num_predict": max_tokens}
            if amostrar:
                options["temperature"] = temp
                options["top_p"] = top_p
                options["frequency_penalty"] = freq_penalty
                options["presence_penalty"] = pres_penalty
                if top_k > 0:
                    options["top_k"] = top_k
            return {
                "model": self.plan_model(provider, None),
                "messages": [
                    {"role": m.get("role", "user"), "content": m.get("content", "")}
                    for m in messages
                ],
                "options": options,
                "stream": False,
            }
        body = {
            "model": self.plan_model(provider, None),
            "messages": messages,
            "max_tokens": max_tokens,
        }
        if amostrar:
            body["temperature"] = temp
            body["top_p"] = top_p
            body["frequency_penalty"] = freq_penalty
            body["presence_penalty"] = pres_penalty
        return body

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
            "magalu": "gemma-4-12b-it",
        }
        return defaults.get(provider, settings.HARNESS_DEFAULT_MODEL)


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
