# TRACE: 008-alta-coesao-baixo-acoplamento | Presets MCP: Controle de Versao (2 presets) | sha256:c9d0e1f2
"""Presets MCP: Controle de Versao (Community)."""

from .base import _api_key_field


PRESETS = [
    # === Controle de Versao ===
    {
        "nome": "GitHub",
        "descricao": "Repos, issues, PRs e CI/CD GitHub",
        "categoria": "code",
        "icon": "🐙",
        "transport_type": "SSE",
        "endpoint_url": "https://api.githubcopilot.com/mcp",
        "requires_api_key": True,
        "api_key_env_var": "GITHUB_TOKEN",
        "config_fields": _api_key_field(
            "Personal Access Token GitHub (ghp_)",
            "Crie um PAT com escopo 'repo' e 'read:org'.",
            "https://github.com/settings/tokens/new?scopes=repo,read:org",
            "GITHUB_TOKEN",
        ),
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
