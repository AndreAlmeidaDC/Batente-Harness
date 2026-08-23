# Regression Watch: 005-mcp-hub-leigo

> Identificador: `005-mcp-hub-leigo`
> Data: `2026-08-22`

## Watch principal

Feature greenfield. Sem regras legadas para vigiar.

| ID | Origem | Regra esperada | Tipo de verificacao | Sinal de violacao |
|----|--------|----------------|---------------------|-------------------|
| W001 | RF-01 | 26 presets com config_fields obrigatorio | presenca | seed_mcp_presets sem config_fields em presets que requerem API key |
| W002 | RF-06 | McpActivationLog registra toda ativacao | presenca | View de ativação sem criar McpActivationLog |
| W003 | RF-03 | Terminologia traduzida nos templates | redação | "STDIO (processo local)" em vez de "Aplicativo local (STDIO)" |
| W004 | RF-05 | Preview obrigatório antes de ativar via copilot | presenca | Ativação direta sem preview |

## Historico de re-extrações

Nenhuma re-extração executada ainda.

## Arquivadas

Nenhum item arquivado.

## Observações

- W001-W004 são itens novos desta feature, não derivados de regras legadas 🟢
- Eles ganham peso de regressão quando uma futura extração `/reversa` sobre o código novo os confirmar
