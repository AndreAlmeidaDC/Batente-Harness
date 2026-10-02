# TRACE: 008-alta-coesao-baixo-acoplamento | Presets MCP: CRM (5 presets) | sha256:e1f2a3b4
"""Presets MCP: CRM (Community + Mercado Eletronico)."""

from .base import _api_key_field


PRESETS = [
    # === CRM ===
    {
        "nome": "HubSpot",
        "descricao": "CRM, marketing e vendas HubSpot",
        "categoria": "crm",
        "icon": "🟠",
        "transport_type": "SSE",
        "endpoint_url": "https://app.hubspot.com/mcp/v1/http",
        "requires_api_key": True,
        "api_key_env_var": "HUBSPOT_API_KEY",
        "config_fields": _api_key_field(
            "Chave da API HubSpot (Private App Token)",
            "Crie uma Private App no HubSpot e copie o token de acesso.",
            "https://app.hubspot.com/settings/integrations/private-apps",
            "HUBSPOT_API_KEY",
        ),
    },
    {
        "nome": "RD Station",
        "descricao": "CRM e marketing automation RD Station",
        "categoria": "crm",
        "icon": "🟢",
        "transport_type": "STDIO",
        "command": "npx",
        "args": ["-y", "mcp-rd-station"],
        "requires_api_key": True,
        "api_key_env_var": "RD_STATION_API_KEY",
        "config_fields": _api_key_field(
            "Chave da API RD Station",
            "Acesse https://app.rdstation.com.br/configuracoes/integracoes, copie o token da API.",
            "https://app.rdstation.com.br/configuracoes/integracoes",
            "RD_STATION_API_KEY",
        ),
    },
    {
        "nome": "Intercom",
        "descricao": "Suporte ao cliente e messenger Intercom",
        "categoria": "crm",
        "icon": "💬",
        "transport_type": "SSE",
        "endpoint_url": "https://mcp.intercom.com/sse",
        "requires_api_key": True,
        "api_key_env_var": "INTERCOM_API_KEY",
        "config_fields": _api_key_field(
            "Chave da API Intercom",
            "Acesse https://www.intercom.com/settings/app-management/api-keys, gere um token de acesso.",
            "https://www.intercom.com/settings/app-management/api-keys",
            "INTERCOM_API_KEY",
        ),
    },
    {
        "nome": "Mercado Eletronico (OData)",
        "descricao": "Procurement: requisicoes, pedidos, cotacoes, contratos, NF-e, ordens de servico e rastreamento via OData Connect do Mercado Eletronico.",
        "categoria": "crm",
        "icon": "🛒",
        "transport_type": "SSE",
        "endpoint_url": "https://mcp.mercadoe.rocks/mcp/sse",
        "requires_api_key": False,
        "api_key_env_var": "",
        "config_fields": [
            {
                "name": "x-client-id",
                "label": "Client ID (Key)",
                "type": "text",
                "required": True,
                "placeholder": "SUA_KEY",
                "help_text": "Client ID obtido no Partner's portal do Mercado Eletronico.",
                "obtention_url": "https://partner.me.com.br/",
                "obtention_label": "Acessar Partner's portal",
            },
            {
                "name": "x-client-secret",
                "label": "Client Secret (Secret)",
                "type": "password",
                "required": True,
                "placeholder": "SEU_SECRET",
                "help_text": "Client Secret obtido no Partner's portal. Mesmo valor usado nas APIs REST.",
            },
            {
                "name": "x-odata-env",
                "label": "Ambiente OData",
                "type": "text",
                "required": True,
                "placeholder": "prod",
                "help_text": "Ambiente de destino: prod (producao), stg (staging) ou trunk (desenvolvimento).",
            },
        ],
    },
]
