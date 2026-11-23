# TRACE: 008-alta-coesao-baixo-acoplamento | Testes dos provedores LLM expandidos. | sha256:3cb6461c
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
    "google": "https://generativelanguage.googleapis.com/v1beta",
    "bedrock": "https://bedrock-runtime.us-east-1.amazonaws.com",
    "alibaba": "https://dashscope-intl.aliyuncs.com/compatible-mode",
    "maritaca": "https://chat.maritaca.ai/api",
}

PROVIDER_CHAT_PATH = {
    "anthropic": "v1/messages",
    "ollama": "api/chat",
    "bedrock": "converse",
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

        assert len(TenantModelConfig.PROVIDER_CHOICES) >= 17


class TestProviderBaseUrls:
    """T047: _base_url() deve retornar a URL correta para cada provider."""

    def _get_roter(self):
        from billing_byok.services.roteador import RoteadorLLM

        return RoteadorLLM()

    @pytest.mark.parametrize(
        "provider,expected_url",
        [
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
            ("google", "https://generativelanguage.googleapis.com/v1beta"),
            ("bedrock", "https://bedrock-runtime.us-east-1.amazonaws.com"),
            ("alibaba", "https://dashscope-intl.aliyuncs.com/compatible-mode"),
            ("maritaca", "https://chat.maritaca.ai/api"),
        ],
    )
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

    @pytest.mark.parametrize(
        "provider,expected_path",
        [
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
            ("alibaba", "v1/chat/completions"),
            ("maritaca", "v1/chat/completions"),
            ("bedrock", "converse"),
        ],
    )
    def test_chat_path(self, provider, expected_path):
        roteador = self._get_roter()
        config = MagicMock(byok_api_base_url="", byok_model_name="test-model")
        path = roteador._chat_path(provider, config)
        assert path == expected_path

    def test_google_chat_path(self):
        roteador = self._get_roter()
        config = MagicMock(byok_api_base_url="", byok_model_name="gemini-2.5-flash")
        path = roteador._chat_path("google", config)
        assert path == "models/gemini-2.5-flash:generateContent"

    def test_google_chat_path_default_model(self):
        roteador = self._get_roter()
        config = MagicMock(byok_api_base_url="", byok_model_name="")
        path = roteador._chat_path("google", config)
        assert path == "models/gemini-2.5-flash:generateContent"


class TestProviderHeaders:
    """T047: Headers devem ser Bearer token para todos OpenAI-compatible."""

    def _get_roter(self):
        from billing_byok.services.roteador import RoteadorLLM

        return RoteadorLLM()

    @pytest.mark.parametrize(
        "provider",
        [
            "openai",
            "deepseek",
            "groq",
            "nvidia",
            "grok",
            "openrouter",
            "together",
            "fireworks",
            "perplexity",
            "deepinfra",
            "alibaba",
            "maritaca",
        ],
    )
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

    def test_google_headers(self):
        roteador = self._get_roter()
        headers = roteador._headers("google", "test-key-123")
        assert headers == {"x-goog-api-key": "test-key-123"}

    def test_bedrock_headers(self):
        roteador = self._get_roter()
        headers = roteador._headers("bedrock", "test-key-123")
        assert headers == {
            "Authorization": "Bearer test-key-123",
            "Content-Type": "application/json",
        }


class TestProviderDefaultModel:
    """T046: plan_model() deve retornar config se disponível, senão fallback."""

    def _get_roter(self):
        from billing_byok.services.roteador import RoteadorLLM

        return RoteadorLLM()

    def test_config_model_overrides_default(self):
        """Config.byok_model_name deve ter prioridade."""
        roteador = self._get_roter()
        config = MagicMock(byok_model_name="meu-modelo-custom")
        assert roteador.plan_model("openai", config) == "meu-modelo-custom"

    def test_fallback_to_settings_when_no_config(self):
        """Sem config, deve usar HARNESS_DEFAULT_MODEL do settings."""
        roteador = self._get_roter()
        model = roteador.plan_model("openai", None)
        assert model is not None

    def test_new_providers_resolve_model(self):
        """Novos providers devem resolver modelo (config ou fallback)."""
        roteador = self._get_roter()
        config = MagicMock(byok_model_name="custom-model")
        for provider in [
            "groq",
            "nvidia",
            "grok",
            "openrouter",
            "together",
            "fireworks",
            "perplexity",
            "deepinfra",
            "google",
            "bedrock",
            "alibaba",
            "maritaca",
        ]:
            model = roteador.plan_model(provider, config)
            assert model == "custom-model", (
                f"Provider '{provider}' deve usar config model, recebeu: {model}"
            )


class TestProviderByokRegistry:
    """T047: Novos providers OpenAI-compatible devem estar em PROVEDORES_BYOK."""

    def test_new_providers_in_byok(self):
        from billing_byok.services.roteador import PROVEDORES_BYOK

        for provider in [
            "groq",
            "nvidia",
            "grok",
            "openrouter",
            "together",
            "fireworks",
            "perplexity",
            "deepinfra",
            "google",
            "bedrock",
            "alibaba",
            "maritaca",
        ]:
            assert provider in PROVEDORES_BYOK, f"Provider '{provider}' não está em PROVEDORES_BYOK"


class TestCorpoComHiperparametros:
    """Hiperparâmetros do `AgentTemplate` entram no corpo, no formato do provedor.

    Sem hiperparâmetros explícitos o corpo não muda (o provedor usa os
    próprios padrões); com eles, cada provedor recebe os campos no seu
    formato nativo.
    """

    MENSAGENS = [
        {"role": "system", "content": "sys"},
        {"role": "user", "content": "oi"},
    ]
    HIPER = {
        "temperature": 0.2,
        "top_p": 0.9,
        "top_k": 40,
        "frequency_penalty": 0.5,
        "presence_penalty": 0.1,
    }

    def _corpo(self, provider, hiper=None):
        from billing_byok.services.roteador import RoteadorLLM

        return RoteadorLLM()._tokens_body(provider, self.MENSAGENS, 512, hiper)

    @pytest.mark.parametrize("provider", ["openai", "anthropic", "google", "bedrock", "ollama"])
    def test_sem_hiperparametros_nao_envia_amostragem(self, provider):
        corpo = str(self._corpo(provider))
        assert "temperature" not in corpo
        assert "top_p" not in corpo
        assert "topP" not in corpo

    def test_openai_compatible_recebe_todos_menos_top_k(self):
        corpo = self._corpo("openai", self.HIPER)
        assert corpo["temperature"] == 0.2
        assert corpo["top_p"] == 0.9
        assert corpo["frequency_penalty"] == 0.5
        assert corpo["presence_penalty"] == 0.1
        assert "top_k" not in corpo  # a API da OpenAI não aceita top_k

    def test_anthropic_recebe_temperature_top_p_e_top_k(self):
        corpo = self._corpo("anthropic", self.HIPER)
        assert corpo["temperature"] == 0.2
        assert corpo["top_p"] == 0.9
        assert corpo["top_k"] == 40

    def test_google_usa_generation_config(self):
        geracao = self._corpo("google", self.HIPER)["generationConfig"]
        assert geracao == {
            "maxOutputTokens": 512,
            "temperature": 0.2,
            "topP": 0.9,
            "topK": 40,
        }

    def test_bedrock_usa_inference_config_sem_top_k(self):
        # A Converse API não aceita topK em inferenceConfig.
        inferencia = self._corpo("bedrock", self.HIPER)["inferenceConfig"]
        assert inferencia == {"maxTokens": 512, "temperature": 0.2, "topP": 0.9}

    def test_ollama_usa_options(self):
        opcoes = self._corpo("ollama", self.HIPER)["options"]
        assert opcoes["temperature"] == 0.2
        assert opcoes["top_p"] == 0.9
        assert opcoes["top_k"] == 40
        assert opcoes["frequency_penalty"] == 0.5
        assert opcoes["presence_penalty"] == 0.1


class TestGraphModelProviderRouting:
    """T048: _por_provedor() deve resolver base_url para novos providers."""

    def _call_por_provedor(self, provider, config, api_key):
        from agente_runtime.grafo.modelo import _por_provedor

        return _por_provedor(provider, config, api_key)

    @pytest.mark.parametrize(
        "provider,expected_base",
        [
            # ChatOpenAI acrescenta /chat/completions: a base precisa já
            # incluir o prefixo de rotas OpenAI-compatível (item 9).
            ("groq", "https://api.groq.com/openai/v1"),
            ("nvidia", "https://integrate.api.nvidia.com/v1"),
            ("grok", "https://api.x.ai/v1"),
            ("openrouter", "https://openrouter.ai/api/v1"),
            ("together", "https://api.together.xyz/v1"),
            ("fireworks", "https://api.fireworks.ai/inference/v1"),
            ("perplexity", "https://api.perplexity.ai"),
            ("deepinfra", "https://api.deepinfra.com/v1/openai"),
            ("google", "https://generativelanguage.googleapis.com/v1beta/openai"),
            ("alibaba", "https://dashscope-intl.aliyuncs.com/compatible-mode"),
            ("maritaca", "https://chat.maritaca.ai/api"),
        ],
    )
    @patch("langchain_openai.ChatOpenAI")
    def test_graph_model_base_url(self, mock_chat, provider, expected_base):
        config = MagicMock(byok_model_name="test-model", byok_api_base_url="")
        self._call_por_provedor(provider, config, "test-key")
        mock_chat.assert_called_once()
        call_kwargs = mock_chat.call_args
        actual_base = call_kwargs.kwargs.get("base_url") or call_kwargs[1].get("base_url")
        assert actual_base == expected_base, (
            f"Provider {provider}: expected {expected_base}, got {actual_base}"
        )

    def test_graph_model_bedrock(self):
        langchain_aws = pytest.importorskip("langchain_aws", reason="langchain_aws não instalado")
        with patch.object(langchain_aws, "ChatBedrock") as mock_bedrock:
            config = MagicMock(
                byok_model_name="anthropic.claude-3-5-haiku-20241022-v1:0", byok_api_base_url=""
            )
            self._call_por_provedor("bedrock", config, "test-key")
            mock_bedrock.assert_called_once()
            call_kwargs = mock_bedrock.call_args
            actual_model = call_kwargs.kwargs.get("model") or call_kwargs[1].get("model")
            assert actual_model == "anthropic.claude-3-5-haiku-20241022-v1:0"
