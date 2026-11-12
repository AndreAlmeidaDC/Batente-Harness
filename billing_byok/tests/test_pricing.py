# TRACE: 008-alta-coesao-baixo-acoplamento | Testes TDD do módulo de pricing de tokens LLM. | sha256:7e7a2153
"""Testes TDD do módulo de pricing de tokens LLM.

Cenários testados:
1. Cálculo de custo para GPT-4o (OpenAI)
2. Cálculo de custo para Gemini Flash (Google)
3. Cálculo com cached tokens (desconto)
4. Fallback quando modelo não existe na tabela
5. Fallback seguro para provedor desconhecido
6. Integração com react_loop._custo()
"""

import pytest
from decimal import Decimal
from unittest.mock import MagicMock, patch


@pytest.mark.django_db
class TestModelPricing:
    """Testes para o modelo ModelPricing."""

    def test_criar_model_pricing(self):
        """Deve criar um registro de pricing válido."""
        from billing_byok.models import ModelPricing

        pricing = ModelPricing.objects.create(
            provider="openai",
            model_name="gpt-4o",
            input_price_per_m=Decimal("5.00"),
            output_price_per_m=Decimal("15.00"),
            cached_input_price_per_m=Decimal("2.50"),
        )
        assert pricing.pk is not None
        assert pricing.provider == "openai"
        assert pricing.model_name == "gpt-4o"
        assert float(pricing.input_price_per_m) == 5.00

    def test_pricing_unico_por_modelo_data(self):
        """Não deve permitir pricing duplicado para mesmo modelo/data."""
        from billing_byok.models import ModelPricing

        ModelPricing.objects.create(
            provider="openai",
            model_name="gpt-4o",
            input_price_per_m=Decimal("5.00"),
            output_price_per_m=Decimal("15.00"),
        )
        with pytest.raises(Exception):
            ModelPricing.objects.create(
                provider="openai",
                model_name="gpt-4o",
                input_price_per_m=Decimal("5.00"),
                output_price_per_m=Decimal("15.00"),
            )


@pytest.mark.django_db
class TestCalcularCustoLLM:
    """Testes para a função calcular_custo_llm."""

    def test_custo_gpt4o_calculado_corretamente(self):
        """Deve calcular custo correto para GPT-4o."""
        from billing_byok.models import ModelPricing
        from billing_byok.services.pricing import calcular_custo_llm

        # Criar pricing para GPT-4o
        ModelPricing.objects.create(
            provider="openai",
            model_name="gpt-4o",
            input_price_per_m=Decimal("5.00"),
            output_price_per_m=Decimal("15.00"),
        )

        usage = {"prompt_tokens": 1000, "completion_tokens": 500}
        custo = calcular_custo_llm("openai", "gpt-4o", usage)

        # (1000/1M * 5.00) + (500/1M * 15.00) = 0.005 + 0.0075 = 0.0125
        assert abs(custo - 0.0125) < 0.0001

    def test_custo_gemini_flash_calculado_corretamente(self):
        """Deve calcular custo correto para Gemini Flash."""
        from billing_byok.models import ModelPricing
        from billing_byok.services.pricing import calcular_custo_llm

        ModelPricing.objects.create(
            provider="google",
            model_name="gemini-2.5-flash",
            input_price_per_m=Decimal("0.075"),
            output_price_per_m=Decimal("0.30"),
        )

        usage = {"prompt_tokens": 2000, "completion_tokens": 1000}
        custo = calcular_custo_llm("google", "gemini-2.5-flash", usage)

        # (2000/1M * 0.075) + (1000/1M * 0.30) = 0.00015 + 0.0003 = 0.00045
        assert abs(custo - 0.00045) < 0.00001

    def test_custo_com_cached_tokens(self):
        """Deve aplicar desconto para tokens cacheados."""
        from billing_byok.models import ModelPricing
        from billing_byok.services.pricing import calcular_custo_llm

        ModelPricing.objects.create(
            provider="openai",
            model_name="gpt-4o",
            input_price_per_m=Decimal("5.00"),
            output_price_per_m=Decimal("15.00"),
            cached_input_price_per_m=Decimal("2.50"),
        )

        usage = {
            "prompt_tokens": 1000,
            "completion_tokens": 500,
            "cached_tokens": 300,  # 300 tokens do cache
        }
        custo = calcular_custo_llm("openai", "gpt-4o", usage)

        # Input: (700/1M * 5.00) + (300/1M * 2.50) = 0.0035 + 0.00075 = 0.00425
        # Output: 500/1M * 15.00 = 0.0075
        # Total: 0.00425 + 0.0075 = 0.01175
        assert abs(custo - 0.01175) < 0.0001

    def test_custo_fallback_quando_modelo_nao_encontrado(self):
        """Deve usar fallback quando modelo não existe na tabela."""
        from billing_byok.services.pricing import calcular_custo_llm

        usage = {"prompt_tokens": 1000, "completion_tokens": 500}
        custo = calcular_custo_llm("openai", "modelo-inexistente", usage)

        # Fallback: (1000/1M * 3) + (500/1M * 15) = 0.003 + 0.0075 = 0.0105
        assert abs(custo - 0.0105) < 0.0001

    def test_custo_provedor_desconhecido(self):
        """Deve usar fallback seguro para provedor desconhecido."""
        from billing_byok.services.pricing import calcular_custo_llm

        usage = {"prompt_tokens": 1000, "completion_tokens": 500}
        custo = calcular_custo_llm("provedor-fantasma", "modelo-x", usage)

        # Fallback padrão
        assert custo > 0

    def test_custo_zero_tokens(self):
        """Deve retornar 0 quando não há tokens."""
        from billing_byok.services.pricing import calcular_custo_llm

        usage = {"prompt_tokens": 0, "completion_tokens": 0}
        custo = calcular_custo_llm("openai", "gpt-4o", usage)

        assert custo == 0.0

    def test_custo_completar_tokens_faltantes(self):
        """Deve lidar com campos faltantes no usage."""
        from billing_byok.services.pricing import calcular_custo_llm

        usage = {}  # Sem campos
        custo = calcular_custo_llm("openai", "gpt-4o", usage)

        assert custo == 0.0


@pytest.mark.django_db
class TestIntegracaoReactLoop:
    """Testes de integração com react_loop._custo()."""

    def test_custo_fallback_funciona(self):
        """Deve garantir que _custo() continua funcionando."""
        from agente_runtime.grafo.react_loop import RuntimeReact

        resposta_mock = MagicMock()
        resposta_mock.usage_metadata = {
            "input_tokens": 1000,
            "output_tokens": 500,
        }

        custo = RuntimeReact._custo(resposta_mock)

        # Fallback antigo: (1000/1M * 3) + (500/1M * 15) = 0.0105
        assert abs(custo - 0.0105) < 0.0001

    def test_custo_sem_usage_metadata(self):
        """Deve retornar 0 quando não há usage_metadata."""
        from agente_runtime.grafo.react_loop import RuntimeReact

        resposta_mock = MagicMock()
        resposta_mock.usage_metadata = None

        custo = RuntimeReact._custo(resposta_mock)

        assert custo == 0.0
