# TRACE: 008-alta-coesao-baixo-acoplamento | 4 presets Docs | sha256:25fcd735
"""Presets MCP: Planilhas e Documentos Community (Locais — STDIO)."""

from .base import _api_key_field


PRESETS = [
    # === Planilhas e Documentos (Community) ===
    {
        "nome": "Excel (CSV)",
        "descricao": "Leitura e escrita de planilhas Excel/CSV",
        "categoria": "docs",
        "icon": "📗",
        "transport_type": "STDIO",
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-excel"],
    },
    {
        "nome": "Word",
        "descricao": "Criacao e edicao de documentos Word",
        "categoria": "docs",
        "icon": "📘",
        "transport_type": "STDIO",
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-word"],
    },
    {
        "nome": "PowerPoint",
        "descricao": "Criacao e edicao de apresentacoes",
        "categoria": "docs",
        "icon": "📙",
        "transport_type": "STDIO",
        "command": "npx",
        "args": ["-y", "@modelcontextprotocol/server-powerpoint"],
    },
]
