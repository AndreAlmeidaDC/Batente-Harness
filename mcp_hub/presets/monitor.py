# TRACE: 008-alta-coesao-baixo-acoplamento | Presets MCP: Monitoramento (3 presets) | sha256:c5d6e7f8
"""Presets MCP: Monitoramento (Community + Microsoft)."""

from .base import _api_key_field


PRESETS = [
    # === Monitoramento ===
    {
        "nome": "Sentry",
        "descricao": "Monitoramento de erros e performance",
        "categoria": "monitor",
        "icon": "🐛",
        "transport_type": "SSE",
        "endpoint_url": "https://mcp.sentry.dev/sse",
        "requires_api_key": True,
        "api_key_env_var": "SENTRY_API_TOKEN",
        "config_fields": _api_key_field(
            "Chave de Auth Sentry",
            "Acesse https://sentry.io/settings/auth-tokens/, gere um token de autenticacao.",
            "https://sentry.io/settings/auth-tokens/",
            "SENTRY_API_TOKEN",
        ),
    },
    {
        "nome": "Datadog",
        "descricao": "Monitoramento e observabilidade",
        "categoria": "monitor",
        "icon": "📊",
        "transport_type": "SSE",
        "endpoint_url": "https://mcp.datadoghq.com/sse",
        "requires_api_key": True,
        "api_key_env_var": "DATADOG_API_KEY",
        "config_fields": _api_key_field(
            "Chave da API Datadog",
            "Acesse https://app.datadoghq.com/organization-settings/api-keys, gere uma chave de API.",
            "https://app.datadoghq.com/organization-settings/api-keys",
            "DATADOG_API_KEY",
        ),
    },
    {
        "nome": "Microsoft Clarity (Oficial)",
        "descricao": "Analytics: buscar dados de heatmaps, sessoes e metricas de usabilidade do Microsoft Clarity.",
        "categoria": "monitor",
        "icon": "📊",
        "transport_type": "STDIO",
        "command": "npx",
        "args": ["-y", "@microsoft/clarity-mcp-server"],
        "requires_api_key": True,
        "api_key_env_var": "CLARITY_API_KEY",
        "config_fields": _api_key_field(
            "Chave da API Microsoft Clarity",
            "Acesse https://clarity.microsoft.com, selecione seu projeto e copie a chave de API.",
            "https://clarity.microsoft.com",
            "CLARITY_API_KEY",
        ),
    },
]
