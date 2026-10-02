# TRACE: 008-alta-coesao-baixo-acoplamento | Presets MCP: helpers base (OAuth/API key fields) | sha256:a1b2c3d4
"""Helpers base para configuração de campos dos presets MCP."""

from __future__ import annotations


def _api_key_field(label, help_text, obtention_url, env_var):
    """Campo padrão para chave de API."""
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
    """Campos OAuth 2.0 padrão para servidores MCP oficiais do Google Workspace.

    Cada preset Google usa 3 campos: client_id, client_secret e access_token.
    O refresh_token é opcional (usado para auto-refresh do access_token).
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
