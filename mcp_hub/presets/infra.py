# TRACE: 008-alta-coesao-baixo-acoplamento | Presets MCP: Infraestrutura (4 presets) | sha256:b4c5d6e7
"""Presets MCP: Infraestrutura (Community + Microsoft)."""

from .base import _api_key_field


PRESETS = [
    # === Infraestrutura ===
    {
        "nome": "Vercel",
        "descricao": "Deploy e gerenciamento de apps Vercel",
        "categoria": "infra",
        "icon": "▲",
        "transport_type": "SSE",
        "endpoint_url": "https://mcp.vercel.com/sse",
        "requires_api_key": True,
        "api_key_env_var": "VERCEL_API_TOKEN",
        "config_fields": _api_key_field(
            "Token de Acesso Vercel",
            "Acesse https://vercel.com/account/tokens, crie um token de acesso.",
            "https://vercel.com/account/tokens",
            "VERCEL_API_TOKEN",
        ),
    },
    {
        "nome": "Cloudflare",
        "descricao": "DNS, CDN e Workers Cloudflare",
        "categoria": "infra",
        "icon": "☁️",
        "transport_type": "SSE",
        "endpoint_url": "https://mcp.cloudflare.com/sse",
        "requires_api_key": True,
        "api_key_env_var": "CLOUDFLARE_API_TOKEN",
        "config_fields": _api_key_field(
            "Token da API Cloudflare",
            "Acesse https://dash.cloudflare.com/profile/api-tokens, crie um token com permissoes necesarias.",
            "https://dash.cloudflare.com/profile/api-tokens",
            "CLOUDFLARE_API_TOKEN",
        ),
    },
    {
        "nome": "Azure MCP (Oficial)",
        "descricao": "All-in-one: todas as ferramentas Azure (Blob, SQL, Key Vault, Cosmos, Functions, etc.) em um unico servidor.",
        "categoria": "infra",
        "icon": "☁️",
        "transport_type": "STDIO",
        "command": "npx",
        "args": ["-y", "@azure/azure-mcp@latest"],
        "requires_api_key": False,
        "config_fields": [],
    },
    {
        "nome": "Webflow",
        "descricao": "Criacao e gestao de sites Webflow",
        "categoria": "infra",
        "icon": "🌐",
        "transport_type": "SSE",
        "endpoint_url": "https://mcp.webflow.com/sse",
        "requires_api_key": True,
        "api_key_env_var": "WEBFLOW_API_TOKEN",
        "config_fields": _api_key_field(
            "Token de Acesso Webflow",
            "Acesse https://webflow.com/dashboard/integrations, gere um token de API.",
            "https://webflow.com/dashboard/integrations",
            "WEBFLOW_API_TOKEN",
        ),
    },
]
