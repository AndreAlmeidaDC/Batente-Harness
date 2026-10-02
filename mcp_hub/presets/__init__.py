# TRACE: 008-alta-coesao-baixo-acoplamento | Presets MCP: merge de todos os modulos (60+ presets) | sha256:e7f8a9b0
"""Merge de todos os presets MCP organizados por categoria.

Importa todos os modulos de categoria e combina em uma lista PRESETS unica.
"""

from .base import _api_key_field, _google_oauth_fields, _m365_oauth_fields, _azure_oauth_fields
from .google_workspace import PRESETS as GOOGLE_PRESETS
from .microsoft_365 import PRESETS as M365_PRESETS
from .azure import PRESETS as AZURE_PRESETS
from .microsoft_tools import PRESETS as MS_TOOLS_PRESETS
from .docs_planilhas import PRESETS as DOCS_PRESETS
from .messaging import PRESETS as MESSAGING_PRESETS
from .gestao import PRESETS as GESTAO_PRESETS
from .code import PRESETS as CODE_PRESETS
from .financeiro import PRESETS as FINANCEIRO_PRESETS
from .crm import PRESETS as CRM_PRESETS
from .busca import PRESETS as BUSCA_PRESETS
from .dados import PRESETS as DADOS_PRESETS
from .infra import PRESETS as INFRA_PRESETS
from .monitor import PRESETS as MONITOR_PRESETS
from .verticais_brasil import PRESETS as VERTICAIS_BR_PRESETS

# Merge ordenado por categoria para facilitar manutencao
PRESETS = (
    GOOGLE_PRESETS
    + M365_PRESETS
    + AZURE_PRESETS
    + MS_TOOLS_PRESETS
    + DOCS_PRESETS
    + MESSAGING_PRESETS
    + GESTAO_PRESETS
    + CODE_PRESETS
    + FINANCEIRO_PRESETS
    + CRM_PRESETS
    + BUSCA_PRESETS
    + DADOS_PRESETS
    + INFRA_PRESETS
    + MONITOR_PRESETS
    + VERTICAIS_BR_PRESETS
)

# Presets que usam campos customizados (fora dos helpers base)
# Mercado Eletronico (OData Connect via MCP) - autenticacao via headers customizados
MERCADO_ELETRONICO_PRESET = {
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
}

# Adiciona preset customizado que nao segue padrao de helpers
PRESETS.append(MERCADO_ELETRONICO_PRESET)

# Exporta helpers base para uso externo se necessario
__all__ = [
    "PRESETS",
    "_api_key_field",
    "_google_oauth_fields",
    "_m365_oauth_fields",
    "_azure_oauth_fields",
]
