# TRACE: 008-alta-coesao-baixo-acoplamento | Presets MCP: Google Workspace (8 presets) | sha256:b2c3d4e5
"""Presets MCP: Google Workspace Oficiais (Streamable HTTP + OAuth 2.0).

Servidores MCP oficiais do Google. Cada produto tem um endpoint proprio.
Auth: OAuth 2.0 (client_id + client_secret + access_token).
Refresh: access_token renovado automaticamente se refresh_token fornecido.
"""

from .base import _google_oauth_fields


PRESETS = [
    # === Google Workspace (Oficiais — Streamable HTTP + OAuth 2.0) ===
    # Servidores MCP oficiais do Google. Cada produto tem um endpoint proprio.
    # Auth: OAuth 2.0 (client_id + client_secret + access_token).
    # Refresh: access_token renovado automaticamente se refresh_token fornecido.
    {
        "nome": "Google Gmail (Oficial)",
        "descricao": "Email: pesquisar, ler, criar rascunhos, gerenciar labels e threads via MCP oficial do Google.",
        "categoria": "email",
        "icon": "📧",
        "transport_type": "STREAMABLE_HTTP",
        "endpoint_url": "https://gmailmcp.googleapis.com/mcp/v1",
        "requires_api_key": False,
        "api_key_env_var": "",
        "config_fields": _google_oauth_fields(),
    },
    {
        "nome": "Google Drive (Oficial)",
        "descricao": "Arquivos: buscar, ler, copiar, criar e gerenciar permissoes de arquivos no Google Drive.",
        "categoria": "docs",
        "icon": "📁",
        "transport_type": "STREAMABLE_HTTP",
        "endpoint_url": "https://drivemcp.googleapis.com/mcp/v1",
        "requires_api_key": False,
        "api_key_env_var": "",
        "config_fields": _google_oauth_fields(),
    },
    {
        "nome": "Google Docs (Oficial)",
        "descricao": "Documentos: ler e atualizar documentos Google Docs com formatacao completa.",
        "categoria": "docs",
        "icon": "📄",
        "transport_type": "STREAMABLE_HTTP",
        "endpoint_url": "https://docsmcp.googleapis.com/mcp/v1",
        "requires_api_key": False,
        "api_key_env_var": "",
        "config_fields": _google_oauth_fields(),
    },
    {
        "nome": "Google Sheets (Oficial)",
        "descricao": "Planilhas: ler, escrever, formatar e manipular planilhas Google Sheets.",
        "categoria": "docs",
        "icon": "📊",
        "transport_type": "STREAMABLE_HTTP",
        "endpoint_url": "https://sheetsmcp.googleapis.com/mcp/v1",
        "requires_api_key": False,
        "api_key_env_var": "",
        "config_fields": _google_oauth_fields(),
    },
    {
        "nome": "Google Slides (Oficial)",
        "descricao": "Apresentacoes: ler e atualizar apresentacoes Google Slides.",
        "categoria": "docs",
        "icon": "📑",
        "transport_type": "STREAMABLE_HTTP",
        "endpoint_url": "https://slidesmcp.googleapis.com/mcp/v1",
        "requires_api_key": False,
        "api_key_env_var": "",
        "config_fields": _google_oauth_fields(),
    },
    {
        "nome": "Google Calendar (Oficial)",
        "descricao": "Agenda: listar, criar, editar e responder a eventos do Google Calendar.",
        "categoria": "email",
        "icon": "📅",
        "transport_type": "STREAMABLE_HTTP",
        "endpoint_url": "https://calendarmcp.googleapis.com/mcp/v1",
        "requires_api_key": False,
        "api_key_env_var": "",
        "config_fields": _google_oauth_fields(),
    },
    {
        "nome": "Google Chat (Oficial)",
        "descricao": "Chat: buscar conversas, listar mensagens e enviar mensagens no Google Chat.",
        "categoria": "messaging",
        "icon": "💬",
        "transport_type": "STREAMABLE_HTTP",
        "endpoint_url": "https://chatmcp.googleapis.com/mcp/v1",
        "requires_api_key": False,
        "api_key_env_var": "",
        "config_fields": _google_oauth_fields(),
    },
    {
        "nome": "Google People (Oficial)",
        "descricao": "Contatos: buscar perfil, contatos e diretorio via API People do Google.",
        "categoria": "crm",
        "icon": "👤",
        "transport_type": "STREAMABLE_HTTP",
        "endpoint_url": "https://people.googleapis.com/mcp/v1",
        "requires_api_key": False,
        "api_key_env_var": "",
        "config_fields": _google_oauth_fields(),
    },
]
