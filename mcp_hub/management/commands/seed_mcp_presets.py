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


def _google_oauth_fields():
    """Campos OAuth 2.0 padrao para servidores MCP oficiais do Google Workspace.

    Cada preset Google usa 3 campos: client_id, client_secret e access_token.
    O refresh_token e opcional (usado para auto-refresh do access_token).
    """
    return [
        {
            "name": "client_id",
            "label": "OAuth Client ID",
            "type": "text",
            "required": True,
            "placeholder": "xxxx.apps.googleusercontent.com",
            "help_text": (
                "ID do cliente OAuth 2.0. Obtenha no Console do Google Cloud > "
                "Google Auth Platform > Clientes > Criar cliente."
            ),
            "obtention_url": "https://console.cloud.google.com/auth/clients/create",
            "obtention_label": "Criar cliente OAuth",
        },
        {
            "name": "client_secret",
            "label": "OAuth Client Secret",
            "type": "password",
            "required": True,
            "placeholder": "GOCSPX-...",
            "help_text": "Segredo do cliente OAuth. Exibido apenas uma vez ao criar o cliente.",
        },
        {
            "name": "access_token",
            "label": "Access Token",
            "type": "password",
            "required": True,
            "placeholder": "ya29.a0AfH6SMB...",
            "help_text": (
                "Token de acesso OAuth. Obtenha via fluxo OAuth ou execute: "
                "gcloud auth print-access-token"
            ),
            "obtention_url": "https://console.cloud.google.com/auth/overview",
            "obtention_label": " Como obter o token",
        },
        {
            "name": "refresh_token",
            "label": "Refresh Token (opcional)",
            "type": "password",
            "required": False,
            "placeholder": "1//0g...",
            "help_text": (
                "Token de refresh para renovacao automatica do access_token. "
                "Se nao informado, o token expira em ~1h e precisa ser reconfigurado."
            ),
        },
    ]


def _m365_oauth_fields():
    """Campos OAuth 2.0 padrao para servidores MCP Microsoft 365.

    Os M365 MCPs remotos usam Microsoft Entra ID (Azure AD) para auth.
    URL base: https://agent365.svc.cloud.microsoft/agents/tenants/{tenant_id}/servers/{server}
    """
    return [
        {
            "name": "tenant_id",
            "label": "Microsoft Entra Tenant ID",
            "type": "text",
            "required": True,
            "placeholder": "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx",
            "help_text": (
                "ID do tenant Microsoft Entra (Azure AD). "
                "Obtenha no Portal Azure > Microsoft Entra ID > Propriedades."
            ),
            "obtention_url": "https://entra.microsoft.com/#view/Microsoft_AAD_IAM/ActiveDirectoryMenuBlade/~/Properties",
            "obtention_label": "Copiar Tenant ID",
        },
        {
            "name": "client_id",
            "label": "App Client ID",
            "type": "text",
            "required": True,
            "placeholder": "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx",
            "help_text": (
                "ID do aplicativo registrado no Microsoft Entra ID. "
                "Crie um app registration em Entra ID > Aplicativos registrados."
            ),
            "obtention_url": "https://entra.microsoft.com/#view/Microsoft_AAD_RegisteredApps/ApplicationsListBlade",
            "obtention_label": "Criar app registration",
        },
        {
            "name": "client_secret",
            "label": "App Client Secret",
            "type": "password",
            "required": True,
            "placeholder": "abc123...",
            "help_text": "Segredo do aplicativo. Criado em Entra ID > App > Certificados e segredos.",
        },
        {
            "name": "access_token",
            "label": "Access Token",
            "type": "password",
            "required": True,
            "placeholder": "eyJ0eXAi...",
            "help_text": (
                "Token de acesso Microsoft Graph. Obtenha via fluxo OAuth com "
                "scopes Mail.ReadWrite, Calendars.ReadWrite, User.Read, etc."
            ),
            "obtention_url": "https://learn.microsoft.com/azure/active-directory/develop/v2-oauth2-client-creds-grant-flow",
            "obtention_label": "Como obter o token",
        },
        {
            "name": "refresh_token",
            "label": "Refresh Token (opcional)",
            "type": "password",
            "required": False,
            "placeholder": "0.AXYA...",
            "help_text": (
                "Token de refresh para renovacao automatica do access_token. "
                "Se nao informado, o token expira e precisa ser reconfigurado."
            ),
        },
    ]


def _azure_oauth_fields():
    """Campos para Azure MCP (local via STDIO, auth via Azure CLI ou service principal)."""
    return [
        {
            "name": "api_key",
            "label": "Azure Subscription ID ou Service Principal",
            "type": "password",
            "required": True,
            "placeholder": "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx",
            "help_text": (
                "ID da assinatura Azure ou credenciais de Service Principal. "
                "Para auth via Azure CLI, execute 'az login' antes de usar."
            ),
            "obtention_url": "https://portal.azure.com/#blade/Microsoft_Azure_Billing/SubscriptionsBlade",
            "obtention_label": "Ver assinaturas",
        }
    ]


PRESETS = [
    # === Google Workspace (Oficiais — Streamable HTTP + OAuth 2.0) ===
    # Servidores MCP oficiais do Google. Cada produto tem um endpoint proprio.
    # Auth: OAuth 2.0 (client_id + client_secret + access_token).
    # Refresh: access_token renovado automaticamente se refresh_token fornecido.
    {"nome": "Google Gmail (Oficial)", "descricao": "Email: pesquisar, ler, criar rascunhos, gerenciar labels e threads via MCP oficial do Google.", "categoria": "email", "icon": "📧",
     "transport_type": "STREAMABLE_HTTP", "endpoint_url": "https://gmailmcp.googleapis.com/mcp/v1",
     "requires_api_key": False, "api_key_env_var": "",
     "config_fields": _google_oauth_fields()},
    {"nome": "Google Drive (Oficial)", "descricao": "Arquivos: buscar, ler, copiar, criar e gerenciar permissoes de arquivos no Google Drive.", "categoria": "docs", "icon": "📁",
     "transport_type": "STREAMABLE_HTTP", "endpoint_url": "https://drivemcp.googleapis.com/mcp/v1",
     "requires_api_key": False, "api_key_env_var": "",
     "config_fields": _google_oauth_fields()},
    {"nome": "Google Docs (Oficial)", "descricao": "Documentos: ler e atualizar documentos Google Docs com formatacao completa.", "categoria": "docs", "icon": "📄",
     "transport_type": "STREAMABLE_HTTP", "endpoint_url": "https://docsmcp.googleapis.com/mcp/v1",
     "requires_api_key": False, "api_key_env_var": "",
     "config_fields": _google_oauth_fields()},
    {"nome": "Google Sheets (Oficial)", "descricao": "Planilhas: ler, escrever, formatar e manipular planilhas Google Sheets.", "categoria": "docs", "icon": "📊",
     "transport_type": "STREAMABLE_HTTP", "endpoint_url": "https://sheetsmcp.googleapis.com/mcp/v1",
     "requires_api_key": False, "api_key_env_var": "",
     "config_fields": _google_oauth_fields()},
    {"nome": "Google Slides (Oficial)", "descricao": "Apresentacoes: ler e atualizar apresentacoes Google Slides.", "categoria": "docs", "icon": "📑",
     "transport_type": "STREAMABLE_HTTP", "endpoint_url": "https://slidesmcp.googleapis.com/mcp/v1",
     "requires_api_key": False, "api_key_env_var": "",
     "config_fields": _google_oauth_fields()},
    {"nome": "Google Calendar (Oficial)", "descricao": "Agenda: listar, criar, editar e responder a eventos do Google Calendar.", "categoria": "email", "icon": "📅",
     "transport_type": "STREAMABLE_HTTP", "endpoint_url": "https://calendarmcp.googleapis.com/mcp/v1",
     "requires_api_key": False, "api_key_env_var": "",
     "config_fields": _google_oauth_fields()},
    {"nome": "Google Chat (Oficial)", "descricao": "Chat: buscar conversas, listar mensagens e enviar mensagens no Google Chat.", "categoria": "messaging", "icon": "💬",
     "transport_type": "STREAMABLE_HTTP", "endpoint_url": "https://chatmcp.googleapis.com/mcp/v1",
     "requires_api_key": False, "api_key_env_var": "",
     "config_fields": _google_oauth_fields()},
    {"nome": "Google People (Oficial)", "descricao": "Contatos: buscar perfil, contatos e diretorio via API People do Google.", "categoria": "crm", "icon": "👤",
     "transport_type": "STREAMABLE_HTTP", "endpoint_url": "https://people.googleapis.com/mcp/v1",
     "requires_api_key": False, "api_key_env_var": "",
     "config_fields": _google_oauth_fields()},

    # === Email e Calendar (Community) ===
    {"nome": "Outlook", "descricao": "Email, calendario e contatos Microsoft", "categoria": "email", "icon": "📨",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-outlook"],
     "requires_api_key": True, "api_key_env_var": "OUTLOOK_API_KEY",
     "config_fields": _api_key_field(
         "Chave da API Outlook",
         "Acesse o Azure Portal, registre um aplicativo e gere um segredo de cliente.",
         "https://portal.azure.com/#blade/Microsoft_AAD_RegisteredApps",
         "OUTLOOK_API_KEY",
     )},

    # === Microsoft 365 (Oficiais — Streamable HTTP + Entra ID OAuth) ===
    # MCPs remotos oficiais da Microsoft para M365.
    # Auth: Microsoft Entra ID OAuth 2.0 (client_credentials ou authorization_code).
    # URL base: https://agent365.svc.cloud.microsoft/agents/tenants/{tenant_id}/servers/{server}
    # Refresh: access_token renovado automaticamente se refresh_token fornecido.
    {"nome": "Microsoft 365 Mail (Oficial)", "descricao": "Email: criar, enviar, responder, pesquisar e gerenciar mensagens Outlook via MCP oficial da Microsoft.",
     "categoria": "email", "icon": "📧",
     "transport_type": "STREAMABLE_HTTP",
     "endpoint_url": "https://agent365.svc.cloud.microsoft/agents/tenants/{tenant_id}/servers/mcp_MailTools",
     "requires_api_key": False, "api_key_env_var": "",
     "config_fields": _m365_oauth_fields()},
    {"nome": "Microsoft 365 Calendar (Oficial)", "descricao": "Agenda: criar, editar, excluir eventos, gerenciar convites e verificar disponibilidade no Outlook Calendar.",
     "categoria": "email", "icon": "📅",
     "transport_type": "STREAMABLE_HTTP",
     "endpoint_url": "https://agent365.svc.cloud.microsoft/agents/tenants/{tenant_id}/servers/mcp_CalendarTools",
     "requires_api_key": False, "api_key_env_var": "",
     "config_fields": _m365_oauth_fields()},
    {"nome": "Microsoft 365 User (Oficial)", "descricao": "Perfil: obter detalhes do usuario, gerente, equipe e reportados diretos via Microsoft Graph.",
     "categoria": "crm", "icon": "👤",
     "transport_type": "STREAMABLE_HTTP",
     "endpoint_url": "https://agent365.svc.cloud.microsoft/agents/tenants/{tenant_id}/servers/mcp_MeServer",
     "requires_api_key": False, "api_key_env_var": "",
     "config_fields": _m365_oauth_fields()},
    {"nome": "Microsoft 365 Copilot Chat (Oficial)", "descricao": "Chat: pesquisar em conteudo M365 (documentos, emails, sites, arquivos, chats) e manter conversas.",
     "categoria": "messaging", "icon": "💬",
     "transport_type": "STREAMABLE_HTTP",
     "endpoint_url": "https://agent365.svc.cloud.microsoft/agents/tenants/{tenant_id}/servers/mcp_M365Copilot",
     "requires_api_key": False, "api_key_env_var": "",
     "config_fields": _m365_oauth_fields()},
    {"nome": "Microsoft Admin Center (Oficial)", "descricao": "Admin: gerenciar usuarios, licencas, dominios e configuracoes do Microsoft 365 Admin Center.",
     "categoria": "infra", "icon": "⚙️",
     "transport_type": "STREAMABLE_HTTP",
     "endpoint_url": "https://agent365.svc.cloud.microsoft/agents/tenants/{tenant_id}/servers/mcp_AdminTools",
     "requires_api_key": False, "api_key_env_var": "",
     "config_fields": _m365_oauth_fields()},

    # === Azure (Locais — STDIO) ===
    {"nome": "Azure MCP (Oficial)", "descricao": "All-in-one: todas as ferramentas Azure (Blob, SQL, Key Vault, Cosmos, Functions, etc.) em um unico servidor.",
     "categoria": "infra", "icon": "☁️",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@azure/azure-mcp@latest"],
     "requires_api_key": False, "config_fields": []},
    {"nome": "Azure DevOps (Oficial)", "descricao": "DevOps: repos, work items, pipelines, build/release no Azure DevOps.",
     "categoria": "code", "icon": "🔀",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@azure-devops/mcp"],
     "requires_api_key": True, "api_key_env_var": "AZURE_DEVOPS_PAT",
     "config_fields": _api_key_field(
         "Personal Access Token Azure DevOps",
         "Crie um PAT no Azure DevOps com permissoes de leitura/escrita.",
         "https://dev.azure.com/_usersSettings/tokens",
         "AZURE_DEVOPS_PAT",
     )},

    # === Microsoft Ferramentas (Locais — STDIO) ===
    {"nome": "Markitdown (Microsoft)", "descricao": "Conversor: transforma PDF, Word, Excel, PowerPoint, HTML e imagens em Markdown.",
     "categoria": "docs", "icon": "📝",
     "transport_type": "STDIO", "command": "uvx", "args": ["markitdown-mcp"],
     "requires_api_key": False, "config_fields": [], "is_system_base": True},
    {"nome": "Microsoft Dev Box (Oficial)", "descricao": "Dev Box: gerenciar pools, configurar ambientes e interagir com Dev Boxes via linguagem natural.",
     "categoria": "infra", "icon": "💻",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@microsoft/devbox-mcp@latest"],
     "requires_api_key": False, "config_fields": []},
    {"nome": "Microsoft Clarity (Oficial)", "descricao": "Analytics: buscar dados de heatmaps, sessoes e metricas de usabilidade do Microsoft Clarity.",
     "categoria": "monitor", "icon": "📊",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@microsoft/clarity-mcp-server"],
     "requires_api_key": True, "api_key_env_var": "CLARITY_API_KEY",
     "config_fields": _api_key_field(
         "Chave da API Microsoft Clarity",
         "Acesse https://clarity.microsoft.com, selecione seu projeto e copie a chave de API.",
         "https://clarity.microsoft.com",
         "CLARITY_API_KEY",
     )},

    # === Planilhas e Documentos (Community) ===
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

    # === Novos MCPs Remotos ===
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

    # === Verticais Brasil (DeHor Labs) ===
    # Todos rodam via uvx (Python) — sem cadastro, sem chave para fiscal/agro.
    {"nome": "Fiscal Brasil", "descricao": "CNPJ, NF-e, NFS-e, SPED, eSocial, Simples Nacional e Reforma Tributaria 2026. 44 tools, zero-cadastro, tabelas offline.",
     "categoria": "fiscal", "icon": "🏛️",
     "transport_type": "STDIO", "command": "uvx", "args": ["mcp-fiscal-brasil@latest"],
     "requires_api_key": False, "config_fields": [], "is_system_base": True},
    {"nome": "Agro Brasil", "descricao": "Cotacoes de boi gordo, soja, milho e leite (CEPEA/Scot), clima, cambio PTAX, exportacoes e calendario de safra CONAB.",
     "categoria": "agro", "icon": "🌱",
     "transport_type": "STDIO", "command": "uvx", "args": ["mcp-agro-brasil@latest"],
     "requires_api_key": False, "config_fields": [], "is_system_base": True},
    {"nome": "Juridico Brasil", "descricao": "Acompanhamento processual no DataJud (CNJ) com 91 tribunais, calculo de prazos em dias uteis (CPC) e monitoramento de processos.",
     "categoria": "juridico", "icon": "⚖️",
     "transport_type": "STDIO", "command": "uvx", "args": ["mcp-juridico-brasil@latest"],
     "requires_api_key": True, "api_key_env_var": "DATAJUD_API_KEY",
     "config_fields": _api_key_field(
         "Chave da API DataJud (CNJ)",
         "Necessaria para consultar processos. Solicite gratuitamente no portal oficial do CNJ. As tools offline (prazos, tribunais) funcionam sem chave.",
         "https://datajud-wiki.cnj.jus.br/api-publica/acesso/",
         "DATAJUD_API_KEY",
     ), "is_system_base": True},

    # === Mercado Eletrônico (OData Connect via MCP) ===
    # Autenticacao via headers customizados (x-client-id + x-client-secret + x-odata-env)
    {"nome": "Mercado Eletronico (OData)", "descricao": "Procurement: requisicoes, pedidos, cotacoes, contratos, NF-e, ordens de servico e rastreamento via OData Connect do Mercado Eletronico.",
     "categoria": "crm", "icon": "🛒",
     "transport_type": "SSE", "endpoint_url": "https://mcp.mercadoe.rocks/mcp/sse",
     "requires_api_key": False, "api_key_env_var": "",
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
     ]},
]


class Command(BaseCommand):
    help = "Cria presets MCP para PMEs (Google Workspace Oficiais, Outlook, Asaas, RD Station, etc.)"

    def add_arguments(self, parser):
        parser.add_argument(
            "--preinstall",
            action="store_true",
            help="Cria McpServerConnector para todos os presets no departamento Demo",
        )
        parser.add_argument(
            "--install-base",
            action="store_true",
            help="Instala presets marcados como is_system_base para todos os tenants ativos",
        )

    def handle(self, *args, **options):
        criados = 0
        atualizados = 0
        nomes_validos = {p["nome"] for p in PRESETS}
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

        desativados = McpPreset.objects.filter(is_active=True).exclude(
            nome__in=nomes_validos
        ).update(is_active=False)
        if desativados:
            self.stdout.write(f"  [-] Desativados {desativados} presets obsoletos")

        self.stdout.write(self.style.SUCCESS(
            f"\nPresets MCP: {criados} criados, {atualizados} atualizados, "
            f"{desativados} desativados (total ativo: {McpPreset.objects.filter(is_active=True).count()})"
        ))

        if options["preinstall"]:
            self._preinstall_connectors()

        if options["install_base"]:
            self._install_system_base()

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

    def _install_system_base(self):
        """Instala presets is_system_base para todos os tenants ativos."""
        from multi_tenant.models import Department, Tenant

        tenants = Tenant.objects.filter(active_plan_status="ACTIVE")
        if not tenants.exists():
            self.stdout.write(self.style.WARNING("  Nenhum tenant ativo encontrado."))
            return

        system_presets = McpPreset.objects.filter(is_active=True, is_system_base=True)
        if not system_presets.exists():
            self.stdout.write(self.style.WARNING("  Nenhum preset system_base encontrado."))
            return

        total_instalados = 0
        for tenant in tenants:
            depto, _ = Department.objects.get_or_create(
                tenant=tenant, name="Geral",
                defaults={"description": "Departamento geral do tenant"}
            )
            for preset in system_presets:
                exists = McpServerConnector.objects.filter(
                    department=depto, preset_origin=preset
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
                        health_status="unknown",
                    )
                    total_instalados += 1
                    self.stdout.write(f"  [BASE] {preset.nome} -> {tenant.name}")

        self.stdout.write(self.style.SUCCESS(
            f"\nSystem base: {total_instalados} conectores instalados em "
            f"{tenants.count()} tenants"
        ))
