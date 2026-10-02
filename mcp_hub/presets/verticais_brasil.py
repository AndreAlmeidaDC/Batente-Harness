# TRACE: 008-alta-coesao-baixo-acoplamento | Presets MCP: Verticais Brasil (3 presets) | sha256:d6e7f8a9
"""Presets MCP: Verticais Brasil (DeHor Labs) — Python via uvx.

Todos rodam via uvx (Python) — sem cadastro, sem chave para fiscal/agro.
"""

from .base import _api_key_field


PRESETS = [
    # === Verticais Brasil (DeHor Labs) ===
    # Todos rodam via uvx (Python) — sem cadastro, sem chave para fiscal/agro.
    {
        "nome": "Fiscal Brasil",
        "descricao": "CNPJ, NF-e, NFS-e, SPED, eSocial, Simples Nacional e Reforma Tributaria 2026. 44 tools, zero-cadastro, tabelas offline.",
        "categoria": "fiscal",
        "icon": "🏛️",
        "transport_type": "STDIO",
        "command": "uvx",
        "args": ["mcp-fiscal-brasil@latest"],
        "requires_api_key": False,
        "config_fields": [],
        "is_system_base": True,
    },
    {
        "nome": "Agro Brasil",
        "descricao": "Cotacoes de boi gordo, soja, milho e leite (CEPEA/Scot), clima, cambio PTAX, exportacoes e calendario de safra CONAB.",
        "categoria": "agro",
        "icon": "🌱",
        "transport_type": "STDIO",
        "command": "uvx",
        "args": ["mcp-agro-brasil@latest"],
        "requires_api_key": False,
        "config_fields": [],
        "is_system_base": True,
    },
    {
        "nome": "Juridico Brasil",
        "descricao": "Acompanhamento processual no DataJud (CNJ) com 91 tribunais, calculo de prazos em dias uteis (CPC) e monitoramento de processos.",
        "categoria": "juridico",
        "icon": "⚖️",
        "transport_type": "STDIO",
        "command": "uvx",
        "args": ["mcp-juridico-brasil@latest"],
        "requires_api_key": True,
        "api_key_env_var": "DATAJUD_API_KEY",
        "config_fields": _api_key_field(
            "Chave da API DataJud (CNJ)",
            "Necessaria para consultar processos. Solicite gratuitamente no portal oficial do CNJ. As tools offline (prazos, tribunais) funcionam sem chave.",
            "https://datajud-wiki.cnj.jus.br/api-publica/acesso/",
            "DATAJUD_API_KEY",
        ),
        "is_system_base": True,
    },
]
