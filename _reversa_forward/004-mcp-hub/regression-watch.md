# Regras sob Vigilância — 004-mcp-hub

> Feature: `004-mcp-hub`

## Watch principal

| ID | Origem | Regra esperada | Tipo | Sinal de violação |
|----|--------|----------------|------|-------------------|
| W001 | legacy-impact.md | App `mcp_hub/` existe com models, serviços, views | presença | Pasta `mcp_hub/` ausente ou models `McpPreset`/`McpServerConnector` não encontrados |
| W002 | legacy-impact.md | 60 presets seedados (incl. verticais BR) | presença | Comando `seed_mcp_presets` não cria presets |
| W003 | legacy-impact.md | Instalação de preset cria `McpServerConnector` do departamento | presença | Instalação de duplicata não bloqueada |
| W004 | legacy-impact.md | Toggle ativar/desativar conector | presença | Conector sem controle de ativação |

## Observações

Nenhuma.

## Histórico de re-extrações

*Inicialmente vazio.*

## Arquivadas

*Inicialmente vazio.*
