# Impacto no Legado — 005-mcp-hub-leigo

> Feature: `005-mcp-hub-leigo`
> Data: `2026-11-14`
> Estado da política de edição do legado: `allowLegacyEdits: true`, `allowedPaths: []`

## Resumo

Entrega o `McpActivationLog` (model com campos: employee FK, preset FK, connector_id UUID, metodo choices, message_text, created_at) com migração e índices, para registro de ativações de presets MCP no modo leigo.

Ações concluídas: **15 de 15** (todas as ações de `actions.md` marcadas `[X]`).

## Arquivos afetados principais

| Arquivo | Componente | Tipo |
|---------|------------|------|
| `mcp_hub/models.py` | `McpActivationLog` | delta-de-dados |
| `mcp_hub/migrations/0002_mcpactivationlog.py` | Migração | delta-de-dados |

## Preservadas

Nenhuma regra existente alterada — estende o model existente do mcp_hub.

## Modificadas

- `mcp_hub/models.py`: `McpActivationLog` adicionado.
- `mcp_hub/migrations/`: migração 0002 adicionada.
