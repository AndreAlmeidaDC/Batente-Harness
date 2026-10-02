# TRACE: 008-alta-coesao-baixo-acoplamento | Presets MCP: Financeiro (5 presets) | sha256:d0e1f2a3
"""Presets MCP: Financeiro (Community + Microsoft)."""

from .base import _api_key_field


PRESETS = [
    # === Financeiro ===
    {
        "nome": "Asaas",
        "descricao": "Cobrancas, PIX, boletos, assinaturas e NF-e",
        "categoria": "financeiro",
        "icon": "💰",
        "transport_type": "SSE",
        "endpoint_url": "https://api.mcp.ai/p_asaas",
        "requires_api_key": True,
        "api_key_env_var": "ASAAS_API_KEY",
        "config_fields": _api_key_field(
            "Chave da API Asaas",
            "Acesse https://api.asaas.com, faca login e copie sua chave de API (Producao ou Homologacao).",
            "https://api.asaas.com",
            "ASAAS_API_KEY",
        ),
    },
    {
        "nome": "Stripe",
        "descricao": "Pagamentos recorrentes e checkout Stripe",
        "categoria": "financeiro",
        "icon": "💳",
        "transport_type": "SSE",
        "endpoint_url": "https://mcp.stripe.com/",
        "requires_api_key": True,
        "api_key_env_var": "STRIPE_API_KEY",
        "config_fields": _api_key_field(
            "Chave secreta Stripe (sk_live_ ou sk_test_)",
            "Copie a chave secreta do painel de chaves da API Stripe.",
            "https://dashboard.stripe.com/apikeys",
            "STRIPE_API_KEY",
        ),
    },
    {
        "nome": "PayPal",
        "descricao": "Pagamentos e cobrancas PayPal",
        "categoria": "financeiro",
        "icon": "🅿️",
        "transport_type": "SSE",
        "endpoint_url": "https://mcp.paypal.com/sse",
        "requires_api_key": True,
        "api_key_env_var": "PAYPAL_API_KEY",
        "config_fields": _api_key_field(
            "Client Secret PayPal",
            "Crie um app no PayPal Developer e copie o Client Secret.",
            "https://developer.paypal.com/dashboard/applications",
            "PAYPAL_API_KEY",
        ),
    },
    {
        "nome": "Square",
        "descricao": "Pagamentos e gestao de negcios Square",
        "categoria": "financeiro",
        "icon": "⬛",
        "transport_type": "SSE",
        "endpoint_url": "https://mcp.squareup.com/sse",
        "requires_api_key": True,
        "api_key_env_var": "SQUARE_ACCESS_TOKEN",
        "config_fields": _api_key_field(
            "Token de Acesso Square",
            "Acesse https://developer.squareup.com/apps, crie um app e gere um token de acesso.",
            "https://developer.squareup.com/apps",
            "SQUARE_ACCESS_TOKEN",
        ),
    },
]
