# TRACE: 008-alta-coesao-baixo-acoplamento | Presets MCP: Busca (3 presets) | sha256:f2a3b4c5
"""Presets MCP: Busca Web (Community)."""

from .base import _api_key_field


PRESETS = [
    # === Busca Web ===
    {
        "nome": "Brave Search",
        "descricao": "Busca web via Brave Search API",
        "categoria": "busca",
        "icon": "🦁",
        "transport_type": "STDIO",
        "command": "npx",
        "args": ["-y", "@brave/brave-search-mcp-server"],
        "requires_api_key": True,
        "api_key_env_var": "BRAVE_API_KEY",
        "config_fields": _api_key_field(
            "Chave da API Brave Search",
            "Acesse https://brave.com/search/api/, crie uma conta e gere sua chave de API.",
            "https://brave.com/search/api/",
            "BRAVE_API_KEY",
        ),
    },
    {
        "nome": "Tavily",
        "descricao": "Busca web otimizada para LLMs",
        "categoria": "busca",
        "icon": "🔍",
        "transport_type": "SSE",
        "endpoint_url": "https://api.tavily.com/mcp/sse",
        "requires_api_key": True,
        "api_key_env_var": "TAVILY_API_KEY",
        "config_fields": _api_key_field(
            "Chave da API Tavily",
            "Acesse https://tavily.com, faca login e copie sua chave de API.",
            "https://tavily.com",
            "TAVILY_API_KEY",
        ),
    },
    {
        "nome": "Wikipedia",
        "descricao": "Busca e artigos da Wikipedia em qualquer idioma",
        "categoria": "busca",
        "icon": "📚",
        "transport_type": "SSE",
        "endpoint_url": "https://wikipediamcpserver.onrender.com/mcp",
        "requires_api_key": False,
        "config_fields": [],
    },
]
