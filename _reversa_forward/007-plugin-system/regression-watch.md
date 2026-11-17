# Regras sob Vigilância — 007-plugin-system

> Feature: `007-plugin-system`

## Watch principal

| ID | Origem (arquivo, seção) | Regra esperada após mudança | Tipo de verificação | Sinal de violação |
|----|-------------------------|-----------------------------|---------------------|-------------------|
| W001 | `legacy-impact.md` — Sistema de plugins | App `plugin/` existe com models, serviços, views, URLs, admin, templates | `presença` | Pasta `plugin/` ausente ou models `Plugin`/`PluginComponent` não encontrados |
| W002 | `legacy-impact.md` — ClaudeCodeAdapter | Adapter suporta manifest.json e .claude-plugin/plugin.json | `presença` | Adapter não reconhece formatos de manifest do plugin |
| W003 | `legacy-impact.md` — PluginRegistry | Registry com cache e logging de auditoria | `presença` | Registry sem cache ou sem log de auditoria de instalação/ativação |
| W004 | `legacy-impact.md` — Multi-tenant | `PluginTenantConfig` para suporte multi-tenant | `presença` | Plugin sem isolamento por tenant |
| W005 | `legacy-impact.md` — Testes de integração | Testes de instalar/ativar/usar skill existem e passam | `presença` | `plugin/tests/test_integration.py` ausente ou testes falhando |

## Observações (sem peso de regressão)

Nenhuma.

## Histórico de re-extrações

*Inicialmente vazio.*

## Arquivadas

*Inicialmente vazio.*
