# Impacto no Legado — 004-mcp-hub

> Feature: `004-mcp-hub`
> Data: `2026-11-14`
> Estado da política de edição do legado: `allowLegacyEdits: true`, `allowedPaths: []`

## Resumo

Entrega o MCP Hub: marketplace e runtime de conexões MCP plug-and-play, com presets, instalação de conectores, toggle ativar/desativar, auditoria e templates. Segue o padrão de app separada (models, views, bridge, Vault, audit).

Ações concluídas: **45 de 45** (todas as ações de `actions.md` marcadas `[X]`).

## Arquivos afetados principais

| Arquivo | Componente | Tipo |
|---------|------------|------|
| `mcp_hub/models.py` | `McpPreset`, `McpServerConnector`, `McpActivationLog` | componente-novo |
| `mcp_hub/services/bridge.py` | Bridge MCP | componente-novo |
| `mcp_hub/views.py` | Views CRUD MCP | componente-novo |
| `mcp_hub/presets/` | 60 presets (incl. verticais BR) | componente-novo |
| `mcp_hub/migrations/` | Migrações do app mcp_hub | delta-de-dados |
| `mcp_hub/admin.py`, `urls.py`, `templates/`, `forms.py` | Admin, URLs, templates, forms | delta-de-contrato-externo |
| `harness_base_pme/settings/base.py` | `mcp_hub` no INSTALLED_APPS | delta-de-contrato-externo |

## Preservadas

Nenhuma regra existente alterada — componente novo independente.

## Modificadas

- `harness_base_pme/settings/base.py`: `mcp_hub` adicionado ao `INSTALLED_APPS`.
- `interface_no_code/templates/base.html`: link do MCP Hub na sidebar.
