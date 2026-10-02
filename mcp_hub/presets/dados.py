# TRACE: 008-alta-coesao-baixo-acoplamento | Presets MCP: Dados (2 presets) | sha256:a3b4c5d6
"""Presets MCP: Banco de Dados (Community)."""

from .base import _api_key_field


PRESETS = [
    # === Banco de Dados ===
    {
        "nome": "Supabase",
        "descricao": "Banco de dados PostgreSQL gerenciado",
        "categoria": "dados",
        "icon": "⚡",
        "transport_type": "SSE",
        "endpoint_url": "https://mcp.supabase.com/sse",
        "requires_api_key": True,
        "api_key_env_var": "SUPABASE_API_KEY",
        "config_fields": _api_key_field(
            "Chave da API Supabase",
            "Acesse https://supabase.com/dashboard, selecione seu projeto e copie a service_role key.",
            "https://supabase.com/dashboard",
            "SUPABASE_API_KEY",
        ),
    },
    {
        "nome": "Neon",
        "descricao": "PostgreSQL serverless na nuvem",
        "categoria": "dados",
        "icon": "🐘",
        "transport_type": "SSE",
        "endpoint_url": "https://mcp.neon.tech/sse",
        "requires_api_key": True,
        "api_key_env_var": "NEON_API_KEY",
        "config_fields": _api_key_field(
            "Chave da API Neon",
            "Acesse https://console.neon.tech, crie um projeto e gere uma chave de API.",
            "https://console.neon.tech",
            "NEON_API_KEY",
        ),
    },
]
