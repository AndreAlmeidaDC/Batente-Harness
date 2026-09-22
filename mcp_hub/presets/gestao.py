# TRACE: 008-alta-coesao-baixo-acoplamento | Presets MCP: Gestao de Projetos (10 presets) | sha256:b8c9d0e1
"""Presets MCP: Gestao de Projetos (Community + Microsoft)."""

from .base import _api_key_field


PRESETS = [
    # === Gestao de Projetos ===
    {"nome": "Notion", "descricao": "Notas, wikis e databases Notion", "categoria": "gestao", "icon": "📝",
     "transport_type": "SSE", "endpoint_url": "https://mcp.notion.com/sse",
     "requires_api_key": True, "api_key_env_var": "NOTION_API_KEY",
     "config_fields": _api_key_field(
         "Chave da API Notion (Token Interno)",
         "Crie uma integracao no Notion e copie o token. O token comeca com 'ntn_'.",
         "https://www.notion.so/profile/integrations",
         "NOTION_API_KEY",
     )},
    {"nome": "Slack", "descricao": "Mensagens e canais Slack", "categoria": "gestao", "icon": "💬",
     "transport_type": "SSE", "endpoint_url": "https://slack.com/mcp",
     "requires_api_key": True, "api_key_env_var": "SLACK_BOT_TOKEN",
     "config_fields": _api_key_field(
         "Token do Bot Slack (xoxb-)",
         "Crie um app no Slack, instale no workspace e copie o Bot User OAuth Token.",
         "https://api.slack.com/apps?new_app=1",
         "SLACK_BOT_TOKEN",
     )},
    {"nome": "Trello", "descricao": "Quadros e cartoes Trello", "categoria": "gestao", "icon": "📋",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-trello"],
     "requires_api_key": True, "api_key_env_var": "TRELLO_API_KEY",
     "config_fields": _api_key_field(
         "Chave da API Trello",
         "Acesse https://trello.com/power-ups/admin, gere um token de API e copie a chave.",
         "https://trello.com/power-ups/admin",
         "TRELLO_API_KEY",
     )},
    {"nome": "Asana", "descricao": "Gestao de projetos e tarefas Asana", "categoria": "gestao", "icon": "✅",
     "transport_type": "SSE", "endpoint_url": "https://mcp.asana.com/sse",
     "requires_api_key": True, "api_key_env_var": "ASANA_API_KEY",
     "config_fields": _api_key_field(
         "Token de Acesso Pessoal Asana",
         "Gere um token de acesso pessoal no console de desenvolvedor da Asana.",
         "https://app.asana.com/0/developer-console",
         "ASANA_API_KEY",
     )},
    {"nome": "Jira", "descricao": "Gestao de projetos e issues Jira", "categoria": "gestao", "icon": "🎯",
     "transport_type": "SSE", "endpoint_url": "https://mcp.atlassian.com/v1/sse",
     "requires_api_key": True, "api_key_env_var": "JIRA_API_KEY",
     "config_fields": _api_key_field(
         "Token de API Atlassian (Jira + Confluence)",
         "Crie um token de API no Atlassian. Funciona para Jira e Confluence.",
         "https://id.atlassian.com/manage-profile/security/api-tokens",
         "JIRA_API_KEY",
     )},
    {"nome": "Linear", "descricao": "Gestao de projetos e issues Linear", "categoria": "gestao", "icon": "📐",
     "transport_type": "SSE", "endpoint_url": "https://mcp.linear.app/sse",
     "requires_api_key": True, "api_key_env_var": "LINEAR_API_KEY",
     "config_fields": _api_key_field(
         "Chave da API Linear",
         "Acesse https://linear.app/settings/api, gere um token de API.",
         "https://linear.app/settings/api",
         "LINEAR_API_KEY",
     )},
    {"nome": "Airtable", "descricao": "Bancos de dados e automacoes Airtable", "categoria": "docs", "icon": "🗃️",
     "transport_type": "SSE", "endpoint_url": "https://mcp.airtable.com/mcp",
     "requires_api_key": True, "api_key_env_var": "AIRTABLE_API_KEY",
     "config_fields": _api_key_field(
         "Chave da API Airtable",
         "Acesse https://airtable.com/create/tokens, gere um token com escopo necessario.",
         "https://airtable.com/create/tokens",
         "AIRTABLE_API_KEY",
     )},
    {"nome": "monday.com", "descricao": "Gestao de projetos e automacoes monday.com", "categoria": "gestao", "icon": "🟣",
     "transport_type": "SSE", "endpoint_url": "https://mcp.monday.com/sse",
     "requires_api_key": True, "api_key_env_var": "MONDAY_API_KEY",
     "config_fields": _api_key_field(
         "Chave da API monday.com",
         "Acesse https://monday.com/apps/manage, crie um app e gere um token de API.",
         "https://monday.com/apps/manage",
         "MONDAY_API_KEY",
     )},
    {"nome": "Box", "descricao": "Gestao de arquivos e conteudo Box", "categoria": "docs", "icon": "📦",
     "transport_type": "SSE", "endpoint_url": "https://mcp.box.com",
     "requires_api_key": True, "api_key_env_var": "BOX_API_KEY",
     "config_fields": _api_key_field(
         "Chave da API Box",
         "Acesse https://app.box.com/developers/console, crie um app e gere um token de acesso.",
         "https://app.box.com/developers/console",
         "BOX_API_KEY",
     )},
    {"nome": "Canva", "descricao": "Criacao e edicao de designs Canva", "categoria": "docs", "icon": "🎨",
     "transport_type": "SSE", "endpoint_url": "https://mcp.canva.com/mcp",
     "requires_api_key": True, "api_key_env_var": "CANVA_API_KEY",
     "config_fields": _api_key_field(
         "Chave da API Canva",
         "Acesse https://www.canva.com/developers/, crie um app Connect e gere um token.",
         "https://www.canva.com/developers/",
         "CANVA_API_KEY",
     )},
]