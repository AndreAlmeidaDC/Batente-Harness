# TRACE: 008-alta-coesao-baixo-acoplamento | Presets MCP: Mensageria (4 presets) | sha256:a7b8c9d0
"""Presets MCP: Mensageria (Community + Microsoft)."""

from .base import _api_key_field


PRESETS = [
    # === Mensageria ===
    {
        "nome": "Outlook",
        "descricao": "Email, calendario e contatos Microsoft",
        "categoria": "email",
        "icon": "📨",
        "transport_type": "STDIO",
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-outlook"],
        "requires_api_key": True,
        "api_key_env_var": "OUTLOOK_API_KEY",
        "config_fields": _api_key_field(
            "Chave da API Outlook",
            "Acesse o Azure Portal, registre um aplicativo e gere um segredo de cliente.",
            "https://portal.azure.com/#blade/Microsoft_AAD_RegisteredApps",
            "OUTLOOK_API_KEY",
        ),
    },
    {
        "nome": "Telegram",
        "descricao": "Envio e recebimento de mensagens Telegram",
        "categoria": "messaging",
        "icon": "✈️",
        "transport_type": "STDIO",
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-telegram"],
        "requires_api_key": True,
        "api_key_env_var": "TELEGRAM_BOT_TOKEN",
        "config_fields": _api_key_field(
            "Token do Bot Telegram",
            "Abra o @BotFather no Telegram, crie um bot e copie o token gerado.",
            "https://t.me/BotFather",
            "TELEGRAM_BOT_TOKEN",
        ),
    },
    {
        "nome": "WhatsApp (Evolution API)",
        "descricao": "Mensagens WhatsApp via Evolution API",
        "categoria": "messaging",
        "icon": "💬",
        "transport_type": "SSE",
        "endpoint_url": "http://localhost:8080/mcp",
        "requires_api_key": True,
        "api_key_env_var": "EVOLUTION_API_KEY",
        "config_fields": _api_key_field(
            "Chave da API Evolution",
            "Acesse o painel da sua instancia Evolution API e copie a chave de API.",
            "https://doc.evolution-api.com/",
            "EVOLUTION_API_KEY",
        ),
    },
    {
        "nome": "Microsoft Teams",
        "descricao": "Canais e mensagens Teams",
        "categoria": "messaging",
        "icon": "💼",
        "transport_type": "STDIO",
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-teams"],
        "requires_api_key": True,
        "api_key_env_var": "TEAMS_API_TOKEN",
        "config_fields": _api_key_field(
            "Token da API Teams",
            "Acesse https://dev.teams.microsoft.com, registre um app e gere um token de acesso.",
            "https://dev.teams.microsoft.com",
            "TEAMS_API_TOKEN",
        ),
    },
]
