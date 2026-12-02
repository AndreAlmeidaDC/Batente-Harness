# Impacto no Legado — 007-plugin-system

> Feature: `007-plugin-system`
> Data: `2026-11-14`
> Estado da política de edição do legado no momento da execução: `allowLegacyEdits: true`, `allowedPaths: []` (projeto inteiro liberado)

## Tabela de arquivos afetados

| Arquivo afetado | Componente | Tipo | Severidade | Justificativa |
|-----------------|------------|------|------------|---------------|
| `plugin/models.py` | `Plugin`, `PluginComponent`, `PluginAuditLog` | componente-novo | HIGH | Models do sistema de plugins (T003) |
| `plugin/migrations/` | Migrações do app plugin | delta-de-dados | HIGH | Migração inicial e PluginTenantConfig (T004) |
| `plugin/services/claude_adapter.py` | ClaudeCodeAdapter | componente-novo | MEDIUM | Adapter para Claude Code, suporta manifest.json e .claude-plugin/plugin.json (T007) |
| `plugin/services/plugin_registry.py` | PluginRegistry | componente-novo | MEDIUM | Registry com cache e logging de auditoria (T008) |
| `plugin/views.py` | Views CRUD de plugins | componente-novo | MEDIUM | list, detail, install, activate, deactivate (T009) |
| `plugin/urls.py` | URLs do app plugin | delta-de-contrato-externo | BAIXO | Rotas do app plugin (T010) |
| `plugin/admin.py` | Admin Django | delta-de-contrato-externo | BAIXO | Integração com admin Django (T011) |
| `plugin/templates/plugin/` | Templates HTML | delta-de-contrato-externo | BAIXO | list, detail, activate (T012) |
| `plugin/signals.py` | Signals de auditoria | componente-novo | BAIXO | Integração com sistema de auditoria existente (T013) |
| `plugin/tests/test_integration.py` | Testes de integração | delta-de-contrato-externo | MEDIUM | Testes de instalar/ativar/usar skill (T014) |
| `plugin/README.md` | Documentação | delta-de-contrato-externo | BAIXO | Documentação de uso (T015) |
| `harness_base_pme/settings/base.py` | Settings Django | delta-de-contrato-externo | MEDIUM | `plugin` adicionado ao INSTALLED_APPS (T002) |

## Diff conceitual por componente

### Sistema de plugins
**Antes:** não existia suporte a plugins externos no harness.
**Depois:** app `plugin/` com models (`Plugin`, `PluginComponent`, `PluginAuditLog`), serviços (`ClaudeCodeAdapter`, `PluginRegistry`), views CRUD, URLs, admin, templates, signals e testes. Suporta manifest.json e .claude-plugin/plugin.json. Inclui `PluginTenantConfig` para multi-tenant.

## Preservadas

Nenhuma regra de negócio existente foi alterada por esta feature — é um novo componente independente.

## Modificadas

- `harness_base_pme/settings/base.py`: `plugin` adicionado ao `INSTALLED_APPS`.
