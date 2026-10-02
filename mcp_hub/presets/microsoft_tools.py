# TRACE: 008-alta-coesao-baixo-acoplamento | Presets MCP: Microsoft Tools (4 presets) | sha256:e5f6a7b8
"""Presets MCP: Microsoft Ferramentas (Locais — STDIO)."""

from .base import _api_key_field


PRESETS = [
    # === Microsoft Ferramentas (Locais — STDIO) ===
    {
        "nome": "Markitdown (Microsoft)",
        "descricao": "Conversor: transforma PDF, Word, Excel, PowerPoint, HTML e imagens em Markdown.",
        "categoria": "docs",
        "icon": "📝",
        "transport_type": "STDIO",
        "command": "uvx",
        "args": ["markitdown-mcp"],
        "requires_api_key": False,
        "config_fields": [],
        "is_system_base": True,
    },
    {
        "nome": "Microsoft Dev Box (Oficial)",
        "descricao": "Dev Box: gerenciar pools, configurar ambientes e interagir com Dev Boxes via linguagem natural.",
        "categoria": "infra",
        "icon": "💻",
        "transport_type": "STDIO",
        "command": "npx",
        "args": ["-y", "@microsoft/devbox-mcp@latest"],
        "requires_api_key": False,
        "config_fields": [],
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
