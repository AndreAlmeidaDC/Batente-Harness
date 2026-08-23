"""Seed command para popular presets MCP para PMEs.

Cria presets pré-configurados dos MCPs mais populares para empresas brasileiras.
Rodar: python manage.py seed_mcp_presets
"""

from django.core.management.base import BaseCommand

from mcp_hub.models import McpPreset


PRESETS = [
    # Email e Calendar
    {"nome": "Gmail", "descricao": "Email, calendário e contatos Google", "categoria": "email", "icon": "📧",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-gmail"],
     "requires_api_key": True, "api_key_env_var": "GMAIL_API_KEY"},
    {"nome": "Outlook", "descricao": "Email, calendário e contatos Microsoft", "categoria": "email", "icon": "📨",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-outlook"],
     "requires_api_key": True, "api_key_env_var": "OUTLOOK_API_KEY"},

    # Planilhas e Documentos
    {"nome": "Google Sheets", "descricao": "Leitura e escrita em planilhas Google", "categoria": "docs", "icon": "📊",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-google-sheets"],
     "requires_api_key": True, "api_key_env_var": "GOOGLE_SHEETS_API_KEY"},
    {"nome": "Google Docs", "descricao": "Criação e edição de documentos Google", "categoria": "docs", "icon": "📄",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-google-docs"],
     "requires_api_key": True, "api_key_env_var": "GOOGLE_DOCS_API_KEY"},
    {"nome": "Excel (CSV)", "descricao": "Leitura e escrita de planilhas Excel/CSV", "categoria": "docs", "icon": "📗",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-excel"]},
    {"nome": "Word", "descricao": "Criação e edição de documentos Word", "categoria": "docs", "icon": "📘",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-word"]},
    {"nome": "PowerPoint", "descricao": "Criação e edição de apresentações", "categoria": "docs", "icon": "📙",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-powerpoint"]},

    # Mensageria
    {"nome": "Telegram", "descricao": "Envio e recebimento de mensagens Telegram", "categoria": "messaging", "icon": "✈️",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-telegram"],
     "requires_api_key": True, "api_key_env_var": "TELEGRAM_BOT_TOKEN"},
    {"nome": "WhatsApp (Evolution API)", "descricao": "Mensagens WhatsApp via Evolution API", "categoria": "messaging", "icon": "💬",
     "transport_type": "SSE", "endpoint_url": "http://localhost:8080/mcp",
     "requires_api_key": True, "api_key_env_var": "EVOLUTION_API_KEY"},
    {"nome": "Instagram", "descricao": "Publicação e gestão de conteúdo Instagram", "categoria": "messaging", "icon": "📷",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-instagram"],
     "requires_api_key": True, "api_key_env_var": "INSTAGRAM_API_KEY"},
    {"nome": "Facebook", "descricao": "Gestão de páginas e anúncios Facebook", "categoria": "messaging", "icon": "👥",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-facebook"],
     "requires_api_key": True, "api_key_env_var": "FACEBOOK_API_KEY"},

    # Publicidade
    {"nome": "Google Ads", "descricao": "Gestão de campanhas Google Ads", "categoria": "ads", "icon": "📢",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-google-ads"],
     "requires_api_key": True, "api_key_env_var": "GOOGLE_ADS_API_KEY"},
    {"nome": "Facebook Ads", "descricao": "Gestão de campanhas Meta Ads", "categoria": "ads", "icon": "📣",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-meta-ads"],
     "requires_api_key": True, "api_key_env_var": "META_ADS_API_KEY"},

    # Gestão de Projetos
    {"nome": "Notion", "descricao": "Notas, wikis e databases Notion", "categoria": "gestao", "icon": "📝",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-notion"],
     "requires_api_key": True, "api_key_env_var": "NOTION_API_KEY"},
    {"nome": "Slack", "descricao": "Mensagens e canais Slack", "categoria": "gestao", "icon": "💬",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-slack"],
     "requires_api_key": True, "api_key_env_var": "SLACK_BOT_TOKEN"},
    {"nome": "Trello", "descricao": "Quadros e cartões Trello", "categoria": "gestao", "icon": "📋",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-trello"],
     "requires_api_key": True, "api_key_env_var": "TRELLO_API_KEY"},
    {"nome": "Asana", "descricao": "Gestão de projetos e tarefas Asana", "categoria": "gestao", "icon": "✅",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-asana"],
     "requires_api_key": True, "api_key_env_var": "ASANA_API_KEY"},
    {"nome": "Jira", "descricao": "Gestão de projetos e issues Jira", "categoria": "gestao", "icon": "🎯",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-jira"],
     "requires_api_key": True, "api_key_env_var": "JIRA_API_KEY"},

    # Controle de Versão
    {"nome": "GitHub", "descricao": "Repos, issues, PRs e CI/CD GitHub", "categoria": "code", "icon": "🐙",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-github"],
     "requires_api_key": True, "api_key_env_var": "GITHUB_TOKEN"},
    {"nome": "GitLab", "descricao": "Repos, issues, MRs e CI/CD GitLab", "categoria": "code", "icon": "🦊",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-gitlab"],
     "requires_api_key": True, "api_key_env_var": "GITLAB_TOKEN"},

    # Financeiro
    {"nome": "Asaas", "descricao": "Cobranças, PIX, boletos, assinaturas e NF-e", "categoria": "financeiro", "icon": "💰",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@codespar/mcp-asaas"],
     "requires_api_key": True, "api_key_env_var": "ASAAS_API_KEY"},
    {"nome": "Stripe", "descricao": "Pagamentos recorrentes e checkout Stripe", "categoria": "financeiro", "icon": "💳",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-stripe"],
     "requires_api_key": True, "api_key_env_var": "STRIPE_API_KEY"},
    {"nome": "PayPal", "descricao": "Pagamentos e cobranças PayPal", "categoria": "financeiro", "icon": "🅿️",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-paypal"],
     "requires_api_key": True, "api_key_env_var": "PAYPAL_API_KEY"},
    {"nome": "Shopify", "descricao": "Gestão de loja Shopify", "categoria": "financeiro", "icon": "🛒",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-shopify"],
     "requires_api_key": True, "api_key_env_var": "SHOPIFY_API_KEY"},

    # CRM
    {"nome": "HubSpot", "descricao": "CRM, marketing e vendas HubSpot", "categoria": "crm", "icon": "🟠",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-hubspot"],
     "requires_api_key": True, "api_key_env_var": "HUBSPOT_API_KEY"},
    {"nome": "RD Station", "descricao": "CRM e marketing automation RD Station", "categoria": "crm", "icon": "🟢",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "mcp-rd-station"],
     "requires_api_key": True, "api_key_env_var": "RD_STATION_API_KEY"},
    {"nome": "Pipedrive", "descricao": "CRM e pipeline de vendas Pipedrive", "categoria": "crm", "icon": "🔵",
     "transport_type": "STDIO", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-pipedrive"],
     "requires_api_key": True, "api_key_env_var": "PIPEDRIVE_API_TOKEN"},

    # === MCPs Remotos (SSE) ===

    # Busca Web
    {"nome": "Brave Search", "descricao": "Busca web via Brave Search API", "categoria": "busca", "icon": "🦁",
     "transport_type": "SSE", "endpoint_url": "https://mcp.brave.com/sse",
     "requires_api_key": True, "api_key_env_var": "BRAVE_API_KEY"},
    {"nome": "Tavily", "descricao": "Busca web otimizada para LLMs", "categoria": "busca", "icon": "🔍",
     "transport_type": "SSE", "endpoint_url": "https://api.tavily.com/mcp/sse",
     "requires_api_key": True, "api_key_env_var": "TAVILY_API_KEY"},

    # Banco de Dados
    {"nome": "Supabase", "descricao": "Banco de dados PostgreSQL gerenciado", "categoria": "dados", "icon": "⚡",
     "transport_type": "SSE", "endpoint_url": "https://mcp.supabase.com/sse",
     "requires_api_key": True, "api_key_env_var": "SUPABASE_API_KEY"},
    {"nome": "Neon", "descricao": "PostgreSQL serverless na nuvem", "categoria": "dados", "icon": "🐘",
     "transport_type": "SSE", "endpoint_url": "https://mcp.neon.tech/sse",
     "requires_api_key": True, "api_key_env_var": "NEON_API_KEY"},
    {"nome": "PlanetScale", "descricao": "Banco de dados MySQL serverless", "categoria": "dados", "icon": "🌐",
     "transport_type": "SSE", "endpoint_url": "https://mcp.planetscale.com/sse",
     "requires_api_key": True, "api_key_env_var": "PLANETSCALE_API_KEY"},

    # Infraestrutura
    {"nome": "Vercel", "descricao": "Deploy e gerenciamento de apps Vercel", "categoria": "infra", "icon": "▲",
     "transport_type": "SSE", "endpoint_url": "https://mcp.vercel.com/sse",
     "requires_api_key": True, "api_key_env_var": "VERCEL_API_TOKEN"},
    {"nome": "Cloudflare", "descricao": "DNS, CDN e Workers Cloudflare", "categoria": "infra", "icon": "☁️",
     "transport_type": "SSE", "endpoint_url": "https://mcp.cloudflare.com/sse",
     "requires_api_key": True, "api_key_env_var": "CLOUDFLARE_API_TOKEN"},

    # Comunicacao
    {"nome": "Discord", "descricao": "Bot e canais Discord", "categoria": "messaging", "icon": "🎮",
     "transport_type": "SSE", "endpoint_url": "https://mcp.discord.com/sse",
     "requires_api_key": True, "api_key_env_var": "DISCORD_BOT_TOKEN"},
    {"nome": "Microsoft Teams", "descricao": "Canais e mensagens Teams", "categoria": "messaging", "icon": "💼",
     "transport_type": "SSE", "endpoint_url": "https://mcp.teams.microsoft.com/sse",
     "requires_api_key": True, "api_key_env_var": "TEAMS_API_TOKEN"},

    # Monitoramento
    {"nome": "Sentry", "descricao": "Monitoramento de erros e performance", "categoria": "monitor", "icon": "🐛",
     "transport_type": "SSE", "endpoint_url": "https://mcp.sentry.io/sse",
     "requires_api_key": True, "api_key_env_var": "SENTRY_API_TOKEN"},
    {"nome": "Datadog", "descricao": "Monitoramento e observabilidade", "categoria": "monitor", "icon": "📊",
     "transport_type": "SSE", "endpoint_url": "https://mcp.datadoghq.com/sse",
     "requires_api_key": True, "api_key_env_var": "DATADOG_API_KEY"},
]


class Command(BaseCommand):
    help = "Cria presets MCP para PMEs (Gmail, Outlook, Asaas, RD Station, etc.)"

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
