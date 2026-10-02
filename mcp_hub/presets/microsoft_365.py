# TRACE: 008-alta-coesao-baixo-acoplamento | Presets MCP: Microsoft 365 (5 presets) | sha256:c3d4e5f6
"""Presets MCP: Microsoft 365 Oficiais (Streamable HTTP + Entra ID OAuth).

MCPs remotos oficiais da Microsoft para M365.
Auth: Microsoft Entra ID OAuth 2.0 (client_credentials ou authorization_code).
URL base: https://agent365.svc.cloud.microsoft/agents/tenants/{tenant_id}/servers/{server}
Refresh: access_token renovado automaticamente se refresh_token fornecido.
"""

from .base import _m365_oauth_fields


PRESETS = [
    # === Microsoft 365 (Oficiais — Streamable HTTP + Entra ID OAuth) ===
    # MCPs remotos oficiais da Microsoft para M365.
    # Auth: Microsoft Entra ID OAuth 2.0 (client_credentials ou authorization_code).
    # URL base: https://agent365.svc.cloud.microsoft/agents/tenants/{tenant_id}/servers/{server}
    # Refresh: access_token renovado automaticamente se refresh_token fornecido.
    {
        "nome": "Microsoft 365 Mail (Oficial)",
        "descricao": "Email: criar, enviar, responder, pesquisar e gerenciar mensagens Outlook via MCP oficial da Microsoft.",
        "categoria": "email",
        "icon": "📧",
        "transport_type": "STREAMABLE_HTTP",
        "endpoint_url": "https://agent365.svc.cloud.microsoft/agents/tenants/{tenant_id}/servers/mcp_MailTools",
        "requires_api_key": False,
        "api_key_env_var": "",
        "config_fields": _m365_oauth_fields(),
    },
    {
        "nome": "Microsoft 365 Calendar (Oficial)",
        "descricao": "Agenda: criar, editar, excluir eventos, gerenciar convites e verificar disponibilidade no Outlook Calendar.",
        "categoria": "email",
        "icon": "📅",
        "transport_type": "STREAMABLE_HTTP",
        "endpoint_url": "https://agent365.svc.cloud.microsoft/agents/tenants/{tenant_id}/servers/mcp_CalendarTools",
        "requires_api_key": False,
        "api_key_env_var": "",
        "config_fields": _m365_oauth_fields(),
    },
    {
        "nome": "Microsoft 365 User (Oficial)",
        "descricao": "Perfil: obter detalhes do usuario, gerente, equipe e reportados diretos via Microsoft Graph.",
        "categoria": "crm",
        "icon": "👤",
        "transport_type": "STREAMABLE_HTTP",
        "endpoint_url": "https://agent365.svc.cloud.microsoft/agents/tenants/{tenant_id}/servers/mcp_MeServer",
        "requires_api_key": False,
        "api_key_env_var": "",
        "config_fields": _m365_oauth_fields(),
    },
    {
        "nome": "Microsoft 365 Copilot Chat (Oficial)",
        "descricao": "Chat: pesquisar em conteudo M365 (documentos, emails, sites, arquivos, chats) e manter conversas.",
        "categoria": "messaging",
        "icon": "💬",
        "transport_type": "STREAMABLE_HTTP",
        "endpoint_url": "https://agent365.svc.cloud.microsoft/agents/tenants/{tenant_id}/servers/mcp_M365Copilot",
        "requires_api_key": False,
        "api_key_env_var": "",
        "config_fields": _m365_oauth_fields(),
    },
    {
        "nome": "Microsoft Admin Center (Oficial)",
        "descricao": "Admin: gerenciar usuarios, licencas, dominios e configuracoes do Microsoft 365 Admin Center.",
        "categoria": "infra",
        "icon": "⚙️",
        "transport_type": "STREAMABLE_HTTP",
        "endpoint_url": "https://agent365.svc.cloud.microsoft/agents/tenants/{tenant_id}/servers/mcp_AdminTools",
        "requires_api_key": False,
        "api_key_env_var": "",
        "config_fields": _m365_oauth_fields(),
    },
]
