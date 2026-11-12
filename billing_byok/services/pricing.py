# TRACE: 008-alta-coesao-baixo-acoplamento | Cálculo custo por ModelPricing | sha256:afbc34d2
"""Serviço de cálculo de custos de tokens LLM.

Fornece a função `calcular_custo_llm()` que busca preços na tabela
`ModelPricing` e calcula o custo real baseado no uso reportado pelo provedor.
Em caso de falha, usa fallback ($3 input, $15 output por 1M tokens).
"""

import logging
from typing import Any, Dict, Optional

from decimal import Decimal

logger = logging.getLogger("billing_byok.pricing")


def calcular_custo_llm(
    provider: str,
    model_name: str,
    usage: Dict[str, Any],
    fallback_input: float = 3.0,
    fallback_output: float = 15.0,
) -> float:
    """Calcula o custo de uma chamada LLM baseado no uso real.

    Args:
        provider: ID do provedor (ex: "openai", "anthropic", "google").
        model_name: ID do modelo (ex: "gpt-4o", "claude-3-5-sonnet").
        usage: Dicionário com contadores de tokens:
            - prompt_tokens: int - Tokens de entrada
            - completion_tokens: int - Tokens de saída
            - cached_tokens: int - Tokens cacheados (opcional, para desconto)
        fallback_input: Preço de fallback para input ($/1M tokens).
        fallback_output: Preço de fallback para output ($/1M tokens).

    Returns:
        Custo em dólares (float).
    """
    from billing_byok.models import ModelPricing

    # Extrair contadores de tokens com defaults seguros
    prompt_tokens = usage.get("prompt_tokens", 0) or 0
    completion_tokens = usage.get("completion_tokens", 0) or 0
    cached_tokens = usage.get("cached_tokens", 0) or 0

    # Se não há tokens, custo é zero
    if prompt_tokens == 0 and completion_tokens == 0:
        return 0.0

    # Buscar pricing na tabela
    try:
        pricing = ModelPricing.objects.get(
            provider=provider,
            model_name=model_name,
            is_active=True,
        )
        input_price = float(pricing.input_price_per_m)
        output_price = float(pricing.output_price_per_m)
        cached_price = (
            float(pricing.cached_input_price_per_m) if pricing.cached_input_price_per_m else None
        )
        logger.debug(
            "Pricing encontrado: %s/%s input=$%.4f output=$%.4f cached=%s",
            provider,
            model_name,
            input_price,
            output_price,
            f"${cached_price:.4f}" if cached_price else "N/A",
        )
    except ModelPricing.DoesNotExist:
        input_price = fallback_input
        output_price = fallback_output
        cached_price = None
        logger.debug(
            "Pricing não encontrado para %s/%s, usando fallback: input=$%.2f output=$%.2f",
            provider,
            model_name,
            input_price,
            output_price,
        )

    # Calcular custo
    custo_input = 0.0
    custo_cached = 0.0
    custo_output = 0.0

    # Input tokens (normais + cacheados)
    if prompt_tokens > 0:
        tokens_normais = prompt_tokens - cached_tokens
        if cached_price is not None and cached_tokens > 0:
            # Tokens normais pagam preço cheio, cacheados pagam preço de cache
            custo_input = (tokens_normais / 1_000_000) * input_price
            custo_cached = (cached_tokens / 1_000_000) * cached_price
        else:
            # Sem cache disponível ou sem tokens cacheados
            custo_input = (prompt_tokens / 1_000_000) * input_price

    # Output tokens
    if completion_tokens > 0:
        custo_output = (completion_tokens / 1_000_000) * output_price

    custo_total = custo_input + custo_cached + custo_output

    logger.debug(
        "Cálculo de custo: input=$%.6f cached=$%.6f output=$%.6f total=$%.6f",
        custo_input,
        custo_cached,
        custo_output,
        custo_total,
    )

    return custo_total
