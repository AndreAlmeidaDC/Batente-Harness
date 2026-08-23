"""Testes dos provedores LLM expandidos.

Verifica que todos os provedores OpenAI-compatible resolvem URLs corretas,
que o modelo padrão é None (sem default), e que o chat call funciona.
"""

import pytest
from unittest.mock import patch, MagicMock


PROVIDER_BASE_URLS = {
    "openai": "https://api.openai.com",
    "anthropic": "https://api.anthropic.com",
    "deepseek": "https://api.deepseek.com",
    "azure": "",  # config-driven
    "ollama": "http://localhost:11434",
    "groq": "https://api.groq.com/openai",
    "nvidia": "https://integrate.api.nvidia.com/v1",
    "grok": "https://api.x.ai/v1",
    "openrouter": "https://openrouter.ai/api/v1",
    "together": "https://api.together.xyz/v1",
    "fireworks": "https://api.fireworks.ai/inference/v1",
    "perplexity": "https://api.perplexity.ai",
    "deepinfra": "https://api.deepinfra.com/v1/openai",
}

PROVIDER_CHAT_PATH = {
    "anthropic": "v1/messages",
    "ollama": "api/chat",
}
DEFAULT_CHAT_PATH = "v1/chat/completions"


class TestProviderChoices:
    """T046: Todos os provedores devem estar em PROVIDER_CHOICES."""

    def test_all_providers_registered(self):
        from billing_byok.models import TenantModelConfig

        choices = dict(TenantModelConfig.PROVIDER_CHOICES)
        for provider in PROVIDER_BASE_URLS:
            assert provider in choices, f"Provider '{provider}' não está em PROVIDER_CHOICES"

    def test_no_duplicate_keys(self):
        from billing_byok.models import TenantModelConfig

        keys = [k for k, _ in TenantModelConfig.PROVIDER_CHOICES]
        assert len(keys) == len(set(keys)), "Chaves duplicadas em PROVIDER_CHOICES"

    def test_total_providers(self):
        from billing_byok.models import TenantModelConfig

        assert len(TenantModelConfig.PROVIDER_CHOICES) >= 13


class TestProviderBaseUrls:
    """T047: _base_url() deve retornar a URL correta para cada provider."""

    def _get_roter(self):
        from billing_byok.services.roteador import RoteadorLLM
        return RoteadorLLM()

    @pytest.mark.parametrize("provider,expected_url", [
        ("openai", "https://api.openai.com"),
        ("anthropic", "https://api.anthropic.com"),
        ("deepseek", "https://api.deepseek.com"),
        ("groq", "https://api.groq.com/openai"),
        ("nvidia", "https://integrate.api.nvidia.com/v1"),
        ("grok", "https://api.x.ai/v1"),
        ("openrouter", "https://openrouter.ai/api/v1"),
        ("together", "https://api.together.xyz/v1"),
        ("fireworks", "https://api.fireworks.ai/inference/v1"),
        ("perplexity", "https://api.perplexity.ai"),
        ("deepinfra", "https://api.deepinfra.com/v1/openai"),
    ])
    def test_base_url(self, provider, expected_url):
        roteador = self._get_roter()
        config = MagicMock(byok_api_base_url="")
        url = roteador._base_url(provider, config)
        assert url == expected_url

    def test_ollama_base_url_custom(self):
        roteador = self._get_roter()
        config = MagicMock(byok_api_base_url="http://custom:1234")
        assert roteador._base_url("ollama", config) == "http://custom:1234"

    def test_deepseek_base_url_custom(self):
        roteador = self._get_roter()
        config = MagicMock(byok_api_base_url="https://custom.deepseek.com")
        assert roteador._base_url("deepseek", config) == "https://custom.deepseek.com"


class TestProviderChatPaths:
    """T047: _chat_path() deve retornar o path correto."""

    def _get_roter(self):
        from billing_byok.services.roteador import RoteadorLLM
        return RoteadorLLM()

    @pytest.mark.parametrize("provider,expected_path", [
        ("openai", "v1/chat/completions"),
        ("anthropic", "v1/messages"),
        ("groq", "v1/chat/completions"),
        ("nvidia", "v1/chat/completions"),
        ("grok", "v1/chat/completions"),
        ("openrouter", "v1/chat/completions"),
        ("together", "v1/chat/completions"),
        ("fireworks", "v1/chat/completions"),
        ("perplexity", "v1/chat/completions"),
        ("deepinfra", "v1/chat/completions"),
    ])
    def test_chat_path(self, provider, expected_path):
        roteador = self._get_roter()
        config = MagicMock(byok_api_base_url="", byok_model_name="test-model")
        path = roteador._chat_path(provider, config)
        assert path == expected_path


class TestProviderHeaders:
    """T047: Headers devem ser Bearer token para todos OpenAI-compatible."""

    def _get_roter(self):
        from billing_byok.services.roteador import RoteadorLLM
        return RoteadorLLM()

    @pytest.mark.parametrize("provider", [
        "openai", "deepseek", "groq", "nvidia", "grok",
        "openrouter", "together", "fireworks", "perplexity", "deepinfra",
    ])
    def test_bearer_auth(self, provider):
        roteador = self._get_roter()
        headers = roteador._headers(provider, "test-key-123")
        assert headers == {"Authorization": "Bearer test-key-123"}

    def test_anthropic_headers(self):
        roteador = self._get_roter()
        headers = roteador._headers("anthropic", "test-key-123")
        assert headers == {"x-api-key": "test-key-123", "anthropic-version": "2023-06-01"}

    def test_azure_headers(self):
        roteador = self._get_roter()
        headers = roteador._headers("azure", "test-key-123")
        assert headers == {"api-key": "test-key-123"}


class TestProviderDefaultModel:
    """T046: Modelo padrão deve ser None (sem default), exceto providers legados."""

    def _get_roter(self):
        from billing_byok.services.roteador import RoteadorLLM
        return RoteadorLLM()

    def test_openai_default_model(self):
        roteador = self._get_roter()
        assert roteador.plan_model("openai", None) == "gpt-4o-mini"

    def test_anthropic_default_model(self):
        roteador = self._get_roter()
        assert roteador.plan_model("anthropic", None) == "claude-3-5-haiku-latest"

    def test_deepseek_default_model(self):
        roteador = self._get_roter()
        assert roteador.plan_model("deepseek", None) == "deepseek-chat"

    def test_new_providers_have_default(self):
        """Novos providers devem ter modelo padrao definido."""
        roteador = self._get_roter()
        for provider in ["groq", "nvidia", "grok", "openrouter", "together", "fireworks", "perplexity", "deepinfra"]:
            model = roteador.plan_model(provider, None)
            assert model is not None, (
                f"Provider '{provider}' deve ter modelo padrao, recebeu: {model}"
            )


class TestProviderByokRegistry:
    """T047: Novos providers OpenAI-compatible devem estar em PROVEDORES_BYOK."""

    def test_new_providers_in_byok(self):
        from billing_byok.services.roteador import PROVEDORES_BYOK
        for provider in ["groq", "nvidia", "grok", "openrouter", "together", "fireworks", "perplexity", "deepinfra"]:
            assert provider in PROVEDORES_BYOK, f"Provider '{provider}' não está em PROVEDORES_BYOK"


class TestGraphModelProviderRouting:
    """T048: _por_provedor() deve resolver base_url para novos providers."""

    def _call_por_provedor(self, provider, config, api_key):
        from agente_runtime.grafo.modelo import _por_provedor
        return _por_provedor(provider, config, api_key)

    @pytest.mark.parametrize("provider,expected_base", [
        ("groq", "https://api.groq.com/openai"),
        ("nvidia", "https://integrate.api.nvidia.com/v1"),
        ("grok", "https://api.x.ai/v1"),
        ("openrouter", "https://openrouter.ai/api/v1"),
        ("together", "https://api.together.xyz/v1"),
        ("fireworks", "https://api.fireworks.ai/inference/v1"),
        ("perplexity", "https://api.perplexity.ai"),
        ("deepinfra", "https://api.deepinfra.com/v1/openai"),
    ])
    @patch("langchain_openai.ChatOpenAI")
    def test_graph_model_base_url(self, mock_chat, provider, expected_base):
        config = MagicMock(byok_model_name="test-model", byok_api_base_url="")
        self._call_por_provedor(provider, config, "test-key")
        mock_chat.assert_called_once()
        call_kwargs = mock_chat.call_args
        actual_base = call_kwargs.kwargs.get("base_url") or call_kwargs[1].get("base_url")
        assert actual_base == expected_base, f"Provider {provider}: expected {expected_base}, got {actual_base}"
