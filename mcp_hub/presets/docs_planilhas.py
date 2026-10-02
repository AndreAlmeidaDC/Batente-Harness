# TRACE: 008-alta-coesao-baixo-acoplamento | Presets MCP: Documentos e Planilhas (4 presets) | sha256:f6a7b8c9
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
