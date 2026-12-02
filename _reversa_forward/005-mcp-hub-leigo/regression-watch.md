# Regras sob Vigilância — 005-mcp-hub-leigo

> Feature: `005-mcp-hub-leigo`

## Watch principal

| ID | Origem | Regra esperada | Tipo | Sinal de violação |
|----|--------|----------------|------|-------------------|
| W001 | legacy-impact.md | Model `McpActivationLog` existe com índices [preset, metodo] e [created_at] | presença | Model ausente ou sem índices |
| W002 | legacy-impact.md | Migração 0002 aplicada | presença | Tabela `mcpactivationlog` não existe |

## Observações

Nenhuma.

## Histórico de re-extrações

*Inicialmente vazio.*

## Arquivadas

*Inicialmente vazio.*
