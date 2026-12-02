# Impacto no Legado — 006-a2a-hub

> Feature: `006-a2a-hub`
> Data: `2026-11-14`
> Estado da política de edição do legado no momento da execução: `allowLegacyEdits: true`, `allowedPaths: []` (projeto inteiro liberado)

## Tabela de arquivos afetados

| Arquivo afetado | Componente | Tipo | Severidade | Justificativa |
|-----------------|------------|------|------------|---------------|
| `a2a_hub/models.py` | `A2aAgentCard`, `A2aConnector`, `A2aDelegationLog` | componente-novo | HIGH | Models do hub A2A: discovery, conectores, log de delegação |
| `a2a_hub/migrations/` | Migrações do app a2a_hub | delta-de-dados | HIGH | Migração inicial dos models A2A |
| `a2a_hub/services/bridge.py` | Bridge A2A | componente-novo | HIGH | `delegar_tarefa()`, `consultar_task()`, `cancelar_task()` com logging e retry |
| `a2a_hub/views.py` | Views A2A | componente-novo | MEDIUM | `a2a_lista`, `a2a_form`, `a2a_detalhe`, `a2a_toggle`, `a2a_testar`, `a2a_importar` |
| `a2a_hub/forms.py` | Forms A2A | componente-novo | MEDIUM | `A2aAgentCardForm`, `A2aConnectorForm` |
| `a2a_hub/urls.py` | URLs do app a2a_hub | delta-de-contrato-externo | BAIXO | 8 rotas do app (T005) |
| `a2a_hub/templates/` | Templates HTML | delta-de-contrato-externo | BAIXO | `a2a_lista.html`, `a2a_form.html`, `a2a_detalhe.html` |
| `a2a_hub/admin.py` | Admin Django | delta-de-contrato-externo | BAIXO | Registro de `A2aAgentCard`, `A2aConnector`, `A2aDelegationLog` no admin |
| `harness_base_pme/settings/base.py` | Settings Django | delta-de-contrato-externo | MEDIUM | `a2a_hub` adicionado ao `INSTALLED_APPS` (T004) |
| `harness_base_pme/urls.py` | URLs raiz | delta-de-contrato-externo | BAIXO | `path("a2a/", include("a2a_hub.urls"))` (T006) |
| `interface_no_code/templates/base.html` | Template base | delta-de-contrato-externo | BAIXO | Link "A2A Hub" na sidebar (T007) |
| `a2a_hub/tests/` | Testes do app | delta-de-contrato-externo | MEDIUM | Testes de models, views e bridge (T008–T030) |

## Diff conceitual por componente

### Protocolo A2A (Agent-to-Agent)
**Antes:** não existia comunicação direta entre agentes do harness.
**Depois:** app `a2a_hub/` implementa o protocolo A2A (JSON-RPC 2.0) com Agent Cards (locais e externas), delegação de tarefas com lifecycle (SUBMITTED → WORKING → COMPLETED/FAILED), health check via a2a-sdk, import de Agent Cards de URL externa, e audit log de todas as delegações.

### Integração com o ecossistema
- Segue o padrão provado do MCP Hub (models, views, bridge, Vault, audit).
- Autenticação via Vault (API Key e Bearer Token).
- Conexões escopadas por tenant no MVP.

## Preservadas

Nenhuma regra de negócio existente foi alterada — é um novo componente independente que se integra ao runtime de agentes.

## Modificadas

- `harness_base_pme/settings/base.py`: `a2a_hub` adicionado ao `INSTALLED_APPS`.
- `harness_base_pme/urls.py`: rota `a2a/` adicionada.
- `interface_no_code/templates/base.html`: link "A2A Hub" na sidebar.
