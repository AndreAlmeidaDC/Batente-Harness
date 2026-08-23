# Legacy Impact: MCP Hub

> Identificador: `004-mcp-hub`
> Data: `2026-08-22`

## Arquivos Afetados

### App `ferramentas/` (remocao de models)

| Arquivo | Impacto | Acao |
|---------|---------|------|
| `ferramentas/models.py` | Remove `McpPreset` e `McpServerConnector` | Alterar |
| `ferramentas/admin.py` | Remove `McpServerConnectorAdmin` | Alterar |
| `ferramentas/bridge_mcp.py` | Import muda de `ferramentas.models` para `mcp_hub.models` | Alterar |
| `ferramentas/tests/test_bridge_mcp.py` | Import muda | Alterar |
| `ferramentas/tests/test_mcp_presets.py` | Move para `mcp_hub/tests/` | Mover |
| `ferramentas/management/commands/seed_mcp_presets.py` | Move para `mcp_hub/` | Mover |

### App `agente_runtime/` (atualizacao de M2M)

| Arquivo | Impacto | Acao |
|---------|---------|------|
| `agente_runtime/models.py` | `mcp_servers` M2M aponta para `mcp_hub.McpServerConnector` | Alterar |
| `agente_runtime/ferramentas.py` | Import muda | Alterar |

### App `interface_no_code/` (remocao de views MCP)

| Arquivo | Impacto | Acao |
|---------|---------|------|
| `interface_no_code/views_mcp.py` | Deletado (views migram para `mcp_hub/`) | Deletar |
| `interface_no_code/urls.py` | Remove rotas MCP, inclui `mcp_hub.urls` | Alterar |
| `interface_no_code/forms.py` | Remove `McpForm` | Alterar |
| `interface_no_code/views_designer.py` | Import muda | Alterar |
| `interface_no_code/views_config.py` | Import muda | Alterar |
| `interface_no_code/views.py` | Import muda (wizard) | Alterar |
| `interface_no_code/test_gestao.py` | Import muda | Alterar |
| `interface_no_code/templates/interface_no_code/mcp/` | Deletado (templates migram) | Deletar |

### App `harness_base_pme/` (configuracao)

| Arquivo | Impacto | Acao |
|---------|---------|------|
| `harness_base_pme/settings/base.py` | Adiciona `mcp_hub` ao `INSTALLED_APPS` | Alterar |
| `harness_base_pme/urls.py` | Adiciona `path("mcp/", include("mcp_hub.urls"))` | Alterar |

## Riscos

| Risco | Severidade | Mitigacao |
|-------|-----------|-----------|
| Migracao perde dados | Alta | `SeparateDatabaseAndState` preserva tabelas |
| M2M quebra agentes existentes | Alta | Migration de dados atualiza FK sem delete |
| Views MCP param de funcionar | Media | Testes de integracao + rollback rapido |
| Templates MCP quebram | Media | Templates sao copiados, nao reescritos |

## Rollback

Se a migracao falhar:
1. Reverter migration `mcp_hub/0001_initial`
2. Reverter migration `ferramentas/0006_remove_mcp_models`
3. Reverter migration `agente_runtime/0011_update_m2m_mcp`
4. Restaurar `ferramentas/models.py` de backup
5. Restaurar `interface_no_code/views_mcp.py` de backup
