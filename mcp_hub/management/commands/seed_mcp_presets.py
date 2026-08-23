"""Seed command para popular presets MCP para PMEs.

Cria presets pre-configurados dos MCPs mais populares para empresas brasileiras.
Rodar: python manage.py seed_mcp_presets
"""

from django.core.management.base import BaseCommand

from mcp_hub.models import McpPreset, McpServerConnector


def _api_key_field(label, help_text, obtention_url, env_var):
    return [
        {
            "name": "api_key",
            "label": label,
            "type": "password",
            "required": True,
            "placeholder": "Cole sua chave aqui",
            "help_text": help_text,
            "obtention_url": obtention_url,
            "obtention_label": "Como obter esta chave",
        }
    ]


PRESETS = [
    # === Email e Calendar ===
    {"nome": "Gmail", "descricao": "Email, calendario e contatos Google", "categoria": "email", "icon": "📧",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-gmail"],
     "requires_api_key": True, "api_key_env_var": "GMAIL_API_KEY",
     "config_fields": _api_key_field(
         "Chave da API Gmail",
         "Acesse o Console do Google Cloud, crie um projeto, habilite a Gmail API e gere uma chave de servico.",
         "https://console.cloud.google.com/apis/credentials",
         "GMAIL_API_KEY",
     )},
    {"nome": "Outlook", "descricao": "Email, calendario e contatos Microsoft", "categoria": "email", "icon": "📨",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-outlook"],
     "requires_api_key": True, "api_key_env_var": "OUTLOOK_API_KEY",
     "config_fields": _api_key_field(
         "Chave da API Outlook",
         "Acesse o Azure Portal, registre um aplicativo e gere um segredo de cliente.",
         "https://portal.azure.com/#blade/Microsoft_AAD_RegisteredApps",
         "OUTLOOK_API_KEY",
     )},

    # === Planilhas e Documentos ===
    {"nome": "Google Sheets", "descricao": "Leitura e escrita em planilhas Google", "categoria": "docs", "icon": "📊",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-google-sheets"],
     "requires_api_key": True, "api_key_env_var": "GOOGLE_SHEETS_API_KEY",
     "config_fields": _api_key_field(
         "Chave da API Google Sheets",
         "Acesse o Console do Google Cloud, habilite a Google Sheets API e gere uma chave de servico.",
         "https://console.cloud.google.com/apis/credentials",
         "GOOGLE_SHEETS_API_KEY",
     )},
    {"nome": "Google Docs", "descricao": "Criacao e edicao de documentos Google", "categoria": "docs", "icon": "📄",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-google-docs"],
     "requires_api_key": True, "api_key_env_var": "GOOGLE_DOCS_API_KEY",
     "config_fields": _api_key_field(
         "Chave da API Google Docs",
         "Acesse o Console do Google Cloud, habilite a Google Docs API e gere uma chave de servico.",
         "https://console.cloud.google.com/apis/credentials",
         "GOOGLE_DOCS_API_KEY",
     )},
    {"nome": "Excel (CSV)", "descricao": "Leitura e escrita de planilhas Excel/CSV", "categoria": "docs", "icon": "📗",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-excel"]},
    {"nome": "Word", "descricao": "Criacao e edicao de documentos Word", "categoria": "docs", "icon": "📘",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-word"]},
    {"nome": "PowerPoint", "descricao": "Criacao e edicao de apresentacoes", "categoria": "docs", "icon": "📙",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-powerpoint"]},

    # === Mensageria ===
    {"nome": "Telegram", "descricao": "Envio e recebimento de mensagens Telegram", "categoria": "messaging", "icon": "✈️",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-telegram"],
     "requires_api_key": True, "api_key_env_var": "TELEGRAM_BOT_TOKEN",
     "config_fields": _api_key_field(
         "Token do Bot Telegram",
         "Abra o @BotFather no Telegram, crie um bot e copie o token gerado.",
         "https://t.me/BotFather",
         "TELEGRAM_BOT_TOKEN",
     )},
    {"nome": "WhatsApp (Evolution API)", "descricao": "Mensagens WhatsApp via Evolution API", "categoria": "messaging", "icon": "💬",
     "transport_type": "SSE", "endpoint_url": "http://localhost:8080/mcp",
     "requires_api_key": True, "api_key_env_var": "EVOLUTION_API_KEY",
     "config_fields": _api_key_field(
         "Chave da API Evolution",
         "Acesse o painel da sua instancia Evolution API e copie a chave de API.",
         "https://doc.evolution-api.com/",
         "EVOLUTION_API_KEY",
     )},
    {"nome": "Instagram", "descricao": "Publicacao e gestao de conteudo Instagram", "categoria": "messaging", "icon": "📷",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-instagram"],
     "requires_api_key": True, "api_key_env_var": "INSTAGRAM_API_KEY",
     "config_fields": _api_key_field(
         "Chave da API Instagram",
         "Acesse o Facebook for Developers, crie um app e gere um token de acesso longo.",
         "https://developers.facebook.com/",
         "INSTAGRAM_API_KEY",
     )},
    {"nome": "Facebook", "descricao": "Gestao de paginas e anuncios Facebook", "categoria": "messaging", "icon": "👥",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-facebook"],
     "requires_api_key": True, "api_key_env_var": "FACEBOOK_API_KEY",
     "config_fields": _api_key_field(
         "Chave da API Facebook",
         "Acesse o Facebook for Developers, crie um app e gere um token de acesso.",
         "https://developers.facebook.com/",
         "FACEBOOK_API_KEY",
     )},

    # === Publicidade ===
    {"nome": "Google Ads", "descricao": "Gestao de campanhas Google Ads", "categoria": "ads", "icon": "📢",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-google-ads"],
     "requires_api_key": True, "api_key_env_var": "GOOGLE_ADS_API_KEY",
     "config_fields": _api_key_field(
         "Chave da API Google Ads",
         "Acesse o Google Ads API Center, crie um cliente de desenvolvedor e gere as credenciais.",
         "https://ads.google.com/",
         "GOOGLE_ADS_API_KEY",
     )},
    {"nome": "Facebook Ads", "descricao": "Gestao de campanhas Meta Ads", "categoria": "ads", "icon": "📣",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-meta-ads"],
     "requires_api_key": True, "api_key_env_var": "META_ADS_API_KEY",
     "config_fields": _api_key_field(
         "Chave da API Meta Ads",
         "Acesse o Facebook for Developers, crie um app com permissao de ads e gere um token.",
         "https://developers.facebook.com/",
         "META_ADS_API_KEY",
     )},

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

    # === Controle de Versao ===
    {"nome": "GitHub", "descricao": "Repos, issues, PRs e CI/CD GitHub", "categoria": "code", "icon": "🐙",
     "transport_type": "SSE", "endpoint_url": "https://api.githubcopilot.com/mcp",
     "requires_api_key": True, "api_key_env_var": "GITHUB_TOKEN",
     "config_fields": _api_key_field(
         "Personal Access Token GitHub (ghp_)",
         "Crie um PAT com escopo 'repo' e 'read:org'.",
         "https://github.com/settings/tokens/new?scopes=repo,read:org",
         "GITHUB_TOKEN",
     )},
    {"nome": "GitLab", "descricao": "Repos, issues, MRs e CI/CD GitLab", "categoria": "code", "icon": "🦊",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-gitlab"],
     "requires_api_key": True, "api_key_env_var": "GITLAB_TOKEN",
     "config_fields": _api_key_field(
         "Personal Access Token GitLab",
         "Acesse https://gitlab.com/-/user_settings/personal_access_tokens, gere um PAT com escopo api.",
         "https://gitlab.com/-/user_settings/personal_access_tokens",
         "GITLAB_TOKEN",
     )},

    # === Financeiro ===
    {"nome": "Asaas", "descricao": "Cobrancas, PIX, boletos, assinaturas e NF-e", "categoria": "financeiro", "icon": "💰",
     "transport_type": "SSE", "endpoint_url": "https://api.mcp.ai/p_asaas",
     "requires_api_key": True, "api_key_env_var": "ASAAS_API_KEY",
     "config_fields": _api_key_field(
         "Chave da API Asaas",
         "Acesse https://api.asaas.com, faca login e copie sua chave de API (Producao ou Homologacao).",
         "https://api.asaas.com",
         "ASAAS_API_KEY",
     )},
    {"nome": "Stripe", "descricao": "Pagamentos recorrentes e checkout Stripe", "categoria": "financeiro", "icon": "💳",
     "transport_type": "SSE", "endpoint_url": "https://mcp.stripe.com/",
     "requires_api_key": True, "api_key_env_var": "STRIPE_API_KEY",
     "config_fields": _api_key_field(
         "Chave secreta Stripe (sk_live_ ou sk_test_)",
         "Copie a chave secreta do painel de chaves da API Stripe.",
         "https://dashboard.stripe.com/apikeys",
         "STRIPE_API_KEY",
     )},
    {"nome": "PayPal", "descricao": "Pagamentos e cobrancas PayPal", "categoria": "financeiro", "icon": "🅿️",
     "transport_type": "SSE", "endpoint_url": "https://mcp.paypal.com/sse",
     "requires_api_key": True, "api_key_env_var": "PAYPAL_API_KEY",
     "config_fields": _api_key_field(
         "Client Secret PayPal",
         "Crie um app no PayPal Developer e copie o Client Secret.",
         "https://developer.paypal.com/dashboard/applications",
         "PAYPAL_API_KEY",
     )},
    {"nome": "Shopify", "descricao": "Gestao de loja Shopify", "categoria": "financeiro", "icon": "🛒",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-shopify"],
     "requires_api_key": True, "api_key_env_var": "SHOPIFY_API_KEY",
     "config_fields": _api_key_field(
         "Chave de Acesso Shopify",
         "No admin da loja, crie um app de desenvolvimento e gere um token de acesso.",
         "https://shopify.dev/docs/apps/build/cli-for-apps",
         "SHOPIFY_API_KEY",
     )},

    # === CRM ===
    {"nome": "HubSpot", "descricao": "CRM, marketing e vendas HubSpot", "categoria": "crm", "icon": "🟠",
     "transport_type": "SSE", "endpoint_url": "https://app.hubspot.com/mcp/v1/http",
     "requires_api_key": True, "api_key_env_var": "HUBSPOT_API_KEY",
     "config_fields": _api_key_field(
         "Chave da API HubSpot (Private App Token)",
         "Crie uma Private App no HubSpot e copie o token de acesso.",
         "https://app.hubspot.com/settings/integrations/private-apps",
         "HUBSPOT_API_KEY",
     )},
    {"nome": "RD Station", "descricao": "CRM e marketing automation RD Station", "categoria": "crm", "icon": "🟢",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "mcp-rd-station"],
     "requires_api_key": True, "api_key_env_var": "RD_STATION_API_KEY",
     "config_fields": _api_key_field(
         "Chave da API RD Station",
         "Acesse https://app.rdstation.com.br/configuracoes/integracoes, copie o token da API.",
         "https://app.rdstation.com.br/configuracoes/integracoes",
         "RD_STATION_API_KEY",
     )},
    {"nome": "Pipedrive", "descricao": "CRM e pipeline de vendas Pipedrive", "categoria": "crm", "icon": "🔵",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-pipedrive"],
     "requires_api_key": True, "api_key_env_var": "PIPEDRIVE_API_TOKEN",
     "config_fields": _api_key_field(
         "Token da API Pipedrive",
         "Acesse https://app.pipedrive.com/settings/api, copie seu token de API pessoal.",
         "https://app.pipedrive.com/settings/api",
         "PIPEDRIVE_API_TOKEN",
     )},

    # === MCPs Remotos (SSE) ===

    # Busca Web
    {"nome": "Brave Search", "descricao": "Busca web via Brave Search API", "categoria": "busca", "icon": "🦁",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@brave/brave-search-mcp-server"],
     "requires_api_key": True, "api_key_env_var": "BRAVE_API_KEY",
     "config_fields": _api_key_field(
         "Chave da API Brave Search",
         "Acesse https://brave.com/search/api/, crie uma conta e gere sua chave de API.",
         "https://brave.com/search/api/",
         "BRAVE_API_KEY",
     )},
    {"nome": "Tavily", "descricao": "Busca web otimizada para LLMs", "categoria": "busca", "icon": "🔍",
     "transport_type": "SSE", "endpoint_url": "https://api.tavily.com/mcp/sse",
     "requires_api_key": True, "api_key_env_var": "TAVILY_API_KEY",
     "config_fields": _api_key_field(
         "Chave da API Tavily",
         "Acesse https://tavily.com, faca login e copie sua chave de API.",
         "https://tavily.com",
         "TAVILY_API_KEY",
     )},
    {"nome": "Wikipedia", "descricao": "Busca e artigos da Wikipedia em qualquer idioma", "categoria": "busca", "icon": "📚",
     "transport_type": "SSE", "endpoint_url": "https://wikipediamcpserver.onrender.com/mcp",
     "requires_api_key": False,
     "config_fields": []},

    # Banco de Dados
    {"nome": "Supabase", "descricao": "Banco de dados PostgreSQL gerenciado", "categoria": "dados", "icon": "⚡",
     "transport_type": "SSE", "endpoint_url": "https://mcp.supabase.com/sse",
     "requires_api_key": True, "api_key_env_var": "SUPABASE_API_KEY",
     "config_fields": _api_key_field(
         "Chave da API Supabase",
         "Acesse https://supabase.com/dashboard, selecione seu projeto e copie a service_role key.",
         "https://supabase.com/dashboard",
         "SUPABASE_API_KEY",
     )},
    {"nome": "Neon", "descricao": "PostgreSQL serverless na nuvem", "categoria": "dados", "icon": "🐘",
     "transport_type": "SSE", "endpoint_url": "https://mcp.neon.tech/sse",
     "requires_api_key": True, "api_key_env_var": "NEON_API_KEY",
     "config_fields": _api_key_field(
         "Chave da API Neon",
         "Acesse https://console.neon.tech, crie um projeto e gere uma chave de API.",
         "https://console.neon.tech",
         "NEON_API_KEY",
     )},
    {"nome": "PlanetScale", "descricao": "Banco de dados MySQL serverless", "categoria": "dados", "icon": "🌐",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-planetscale"],
     "requires_api_key": True, "api_key_env_var": "PLANETSCALE_API_KEY",
     "config_fields": _api_key_field(
         "Chave da API PlanetScale",
         "Acesse https://app.planetscale.com, selecione seu projeto e gere uma Service Token.",
         "https://app.planetscale.com",
         "PLANETSCALE_API_KEY",
     )},

    # Infraestrutura
    {"nome": "Vercel", "descricao": "Deploy e gerenciamento de apps Vercel", "categoria": "infra", "icon": "▲",
     "transport_type": "SSE", "endpoint_url": "https://mcp.vercel.com/sse",
     "requires_api_key": True, "api_key_env_var": "VERCEL_API_TOKEN",
     "config_fields": _api_key_field(
         "Token de Acesso Vercel",
         "Acesse https://vercel.com/account/tokens, crie um token de acesso.",
         "https://vercel.com/account/tokens",
         "VERCEL_API_TOKEN",
     )},
    {"nome": "Cloudflare", "descricao": "DNS, CDN e Workers Cloudflare", "categoria": "infra", "icon": "☁️",
     "transport_type": "SSE", "endpoint_url": "https://mcp.cloudflare.com/sse",
     "requires_api_key": True, "api_key_env_var": "CLOUDFLARE_API_TOKEN",
     "config_fields": _api_key_field(
         "Token da API Cloudflare",
         "Acesse https://dash.cloudflare.com/profile/api-tokens, crie um token com permissoes necesarias.",
         "https://dash.cloudflare.com/profile/api-tokens",
         "CLOUDFLARE_API_TOKEN",
     )},

    # Comunicacao
    {"nome": "Discord", "descricao": "Bot e canais Discord", "categoria": "messaging", "icon": "🎮",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-discord"],
     "requires_api_key": True, "api_key_env_var": "DISCORD_BOT_TOKEN",
     "config_fields": _api_key_field(
         "Token do Bot Discord",
         "Acesse https://discord.com/developers/applications, crie um app, configure o bot e copie o token.",
         "https://discord.com/developers/applications",
         "DISCORD_BOT_TOKEN",
     )},
    {"nome": "Microsoft Teams", "descricao": "Canais e mensagens Teams", "categoria": "messaging", "icon": "💼",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-teams"],
     "requires_api_key": True, "api_key_env_var": "TEAMS_API_TOKEN",
     "config_fields": _api_key_field(
         "Token da API Teams",
         "Acesse https://dev.teams.microsoft.com, registre um app e gere um token de acesso.",
         "https://dev.teams.microsoft.com",
         "TEAMS_API_TOKEN",
     )},

    # Monitoramento
    {"nome": "Sentry", "descricao": "Monitoramento de erros e performance", "categoria": "monitor", "icon": "🐛",
     "transport_type": "SSE", "endpoint_url": "https://mcp.sentry.dev/sse",
     "requires_api_key": True, "api_key_env_var": "SENTRY_API_TOKEN",
     "config_fields": _api_key_field(
         "Chave de Auth Sentry",
         "Acesse https://sentry.io/settings/auth-tokens/, gere um token de autenticacao.",
         "https://sentry.io/settings/auth-tokens/",
         "SENTRY_API_TOKEN",
     )},
    {"nome": "Datadog", "descricao": "Monitoramento e observabilidade", "categoria": "monitor", "icon": "📊",
     "transport_type": "SSE", "endpoint_url": "https://mcp.datadoghq.com/sse",
     "requires_api_key": True, "api_key_env_var": "DATADOG_API_KEY",
     "config_fields": _api_key_field(
         "Chave da API Datadog",
         "Acesse https://app.datadoghq.com/organization-settings/api-keys, gere uma chave de API.",
         "https://app.datadoghq.com/organization-settings/api-keys",
         "DATADOG_API_KEY",
     )},

    # === Novos MCPs Remotos Oficiais ===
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
    {"nome": "Intercom", "descricao": "Suporte ao cliente e messenger Intercom", "categoria": "crm", "icon": "💬",
     "transport_type": "SSE", "endpoint_url": "https://mcp.intercom.com/sse",
     "requires_api_key": True, "api_key_env_var": "INTERCOM_API_KEY",
     "config_fields": _api_key_field(
         "Chave da API Intercom",
         "Acesse https://www.intercom.com/settings/app-management/api-keys, gere um token de acesso.",
         "https://www.intercom.com/settings/app-management/api-keys",
         "INTERCOM_API_KEY",
     )},
    {"nome": "Webflow", "descricao": "Criacao e gestao de sites Webflow", "categoria": "infra", "icon": "🌐",
     "transport_type": "SSE", "endpoint_url": "https://mcp.webflow.com/sse",
     "requires_api_key": True, "api_key_env_var": "WEBFLOW_API_TOKEN",
     "config_fields": _api_key_field(
         "Token de Acesso Webflow",
         "Acesse https://webflow.com/dashboard/integrations, gere um token de API.",
         "https://webflow.com/dashboard/integrations",
         "WEBFLOW_API_TOKEN",
     )},
    {"nome": "Square", "descricao": "Pagamentos e gestao de negcios Square", "categoria": "financeiro", "icon": "⬛",
     "transport_type": "SSE", "endpoint_url": "https://mcp.squareup.com/sse",
     "requires_api_key": True, "api_key_env_var": "SQUARE_ACCESS_TOKEN",
     "config_fields": _api_key_field(
         "Token de Acesso Square",
         "Acesse https://developer.squareup.com/apps, crie um app e gere um token de acesso.",
         "https://developer.squareup.com/apps",
         "SQUARE_ACCESS_TOKEN",
     )},
]


class Command(BaseCommand):
    help = "Cria presets MCP para PMEs (Gmail, Outlook, Asaas, RD Station, etc.)"

    def add_arguments(self, parser):
        parser.add_argument(
            "--preinstall",
            action="store_true",
            help="Cria McpServerConnector para todos os presets no departamento Demo",
        )

    def handle(self, *args, **options):
        criados = 0
        atualizados = 0
        for preset_data in PRESETS:
            obj, created = McpPreset.objects.update_or_create(
                nome=preset_data["nome"],
                defaults=preset_data,
            )
            if created:
                criados += 1
                self.stdout.write(f"  [OK] Criado: {obj}")
            else:
                atualizados += 1
                self.stdout.write(f"  [~] Atualizado: {obj}")

        self.stdout.write(self.style.SUCCESS(
            f"\nPresets MCP: {criados} criados, {atualizados} atualizados "
            f"(total: {McpPreset.objects.count()})"
        ))

        if options["preinstall"]:
            self._preinstall_connectors()

    def _preinstall_connectors(self):
        """Cria McpServerConnector para todos os presets no departamento Demo."""
        from multi_tenant.models import Department, Tenant

        try:
            tenant = Tenant.objects.get(name="Empresa Demo")
        except Tenant.DoesNotExist:
            self.stdout.write(self.style.WARNING(
                "  Tenant 'Empresa Demo' nao encontrado. Pulando pre-install."
            ))
            return

        depto, _ = Department.objects.get_or_create(
            tenant=tenant, name="Demo", defaults={"description": "Departamento Demo"}
        )

        presets = McpPreset.objects.filter(is_active=True)
        criados = 0
        for preset in presets:
            exists = McpServerConnector.objects.filter(
                department=depto, name=preset.nome
            ).exists()
            if not exists:
                McpServerConnector.objects.create(
                    tenant=tenant,
                    department=depto,
                    name=preset.nome,
                    transport_type=preset.transport_type,
                    command=preset.command,
                    args=preset.args,
                    endpoint_url=preset.endpoint_url,
                    preset_origin=preset,
                    is_active=True,
                    health_status="pending",
                )
                criados += 1
                self.stdout.write(f"  [PRE-INSTALL] {preset.nome}")

        self.stdout.write(self.style.SUCCESS(
            f"\nPre-install: {criados} conectores criados no departamento Demo "
            f"(total: {McpServerConnector.objects.filter(department=depto).count()})"
        ))
