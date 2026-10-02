# TRACE: 008-alta-coesao-baixo-acoplamento | Presets MCP: Azure (2 presets) | sha256:d4e5f6a7
"""Presets MCP: Azure (Locais — STDIO)."""

from .base import _api_key_field, _azure_oauth_fields


PRESETS = [
    # === Azure (Locais — STDIO) ===
    {
        "nome": "Azure MCP (Oficial)",
        "descricao": "All-in-one: todas as ferramentas Azure (Blob, SQL, Key Vault, Cosmos, Functions, etc.) em um unico servidor.",
        "categoria": "infra",
        "icon": "☁️",
        "transport_type": "STDIO",
        "command": "npx",
        "args": ["-y", "@azure/azure-mcp@latest"],
        "requires_api_key": False,
        "config_fields": [],
    },
    {
        "nome": "Azure DevOps (Oficial)",
        "descricao": "DevOps: repos, work items, pipelines, build/release no Azure DevOps.",
        "categoria": "code",
        "icon": "🔀",
        "transport_type": "STDIO",
        "command": "npx",
        "args": ["-y", "@azure-devops/mcp"],
        "requires_api_key": True,
        "api_key_env_var": "AZURE_DEVOPS_PAT",
        "config_fields": _api_key_field(
            "Personal Access Token Azure DevOps",
            "Crie um PAT no Azure DevOps com permissoes de leitura/escrita.",
            "https://dev.azure.com/_usersSettings/tokens",
            "AZURE_DEVOPS_PAT",
        ),
    },
]
