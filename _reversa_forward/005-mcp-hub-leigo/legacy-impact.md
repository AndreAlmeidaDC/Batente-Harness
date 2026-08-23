# Legacy Impact: 005-mcp-hub-leigo

> Identificador: `005-mcp-hub-leigo`
> Data: `2026-08-22`
> Ancora: greenfield (prd.md + specs SDD)

Feature greenfield, sem legado pre-existente. Ancora: prd.md + specs SDD.

## Arquivos criados

| Arquivo afetado | Componente | Tipo | Severidade | Justificativa |
|-----------------|------------|------|------------|---------------|
| `mcp_hub/models.py` | McpActivationLog | componente-novo | LOW | Model de audit log para ativações MCP |
| `mcp_hub/migrations/0002_mcpactivationlog.py` | McpActivationLog | componente-novo | LOW | Migration do novo model |
| `mcp_hub/tests/test_activation_log.py` | McpActivationLog | componente-novo | LOW | Testes do model |
| `mcp_hub/tests/test_copilot.py` | Copilot | componente-novo | LOW | Testes do copilot |
| `mcp_hub/tests/test_obtention_url.py` | Obtention URL | componente-novo | LOW | Testes do template |

## Arquivos modificados

| Arquivo afetado | Componente | Tipo | Severidade | Justificativa |
|-----------------|------------|------|------------|---------------|
| `mcp_hub/views.py` | mcp_lista, mcp_instalar, mcp_ativar | regra-alterada | MEDIUM | Adicionado copilot LLM, audit log |
| `mcp_hub/admin.py` | McpActivationLog | componente-novo | LOW | Admin do novo model |
| `mcp_hub/templates/mcp_hub/mcp_lista.html` | mcp_lista | contrato-alterado | MEDIUM | Campo de busca com copilot, terminologia |
| `mcp_hub/templates/mcp_hub/mcp_ativar.html` | mcp_ativar | contrato-alterado | MEDIUM | Renderiza obtention_url |
| `mcp_hub/templates/mcp_hub/mcp_detalhe.html` | mcp_detalhe | regra-alterada | LOW | Terminologia traduzida |
| `mcp_hub/management/commands/seed_mcp_presets.py` | seed | regra-alterada | MEDIUM | 26 presets com config_fields |

## Preservadas

N/A (greenfield).

## Modificadas

N/A (greenfield).
