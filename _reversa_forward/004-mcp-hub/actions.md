# Actions: MCP Hub — Marketplace Plug-and-Play

> Identificador: `004-mcp-hub`
> Data: `2026-08-22`
> Feature anterior: `003-motor-de-agentes` (Fase 7 — MCP Presets)

## Resumo

| Metrica | Valor |
|---------|-------|
| Total de acoes | 45 |
| Paralelizaveis (`[//]`) | 12 |
| Maior cadeia de dependencia | 6 |
| Fases | 4 (Setup, Models, Views, Tests) |

---

## Fase 1 — Setup da App `mcp_hub/`

| ID | Descricao | Dependencias | Paralelismo | Arquivo alvo | Confidencia | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T101 | Criar estrutura basica da app: `mcp_hub/__init__.py`, `apps.py` (`McpHubConfig`), `admin.py` | - | - | `mcp_hub/` | 🟢 | `[X]` |
| T102 | Criar `mcp_hub/models.py` com `McpPreset` e `McpServerConnector` (copia de `ferramentas/models.py` + novos campos) | T101 | - | `mcp_hub/models.py` | 🟢 | `[X]` |
| T103 | Migration `0001_initial` com `SeparateDatabaseAndState` (tabelas apontam para `ferramentas_*` existentes) | T102 | - | `mcp_hub/migrations/0001_initial.py` | 🟢 | `[X]` |
| T104 | Adicionar `mcp_hub` ao `INSTALLED_APPS` em `settings/base.py` | T101 | - | `harness_base_pme/settings/base.py` | 🟢 | `[X]` |
| T105 | Criar `mcp_hub/services/__init__.py`, `connector.py` (migrado de `ferramentas/mcp.py`), `bridge.py` (migrado de `ferramentas/bridge_mcp.py`) | T101 | - | `mcp_hub/services/` | 🟢 | `[X]` |
| T106 | Criar `mcp_hub/services/credentials.py` com `McpCredentialService` (wrapper do Vault) | T105 | - | `mcp_hub/services/credentials.py` | 🟢 | `[X]` |

---

## Fase 2 — Models e Migrations

| ID | Descricao | Dependencias | Paralelismo | Arquivo alvo | Confidencia | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T107 | Adicionar campo `config_fields` (JSONField) ao `McpPreset` em `mcp_hub/models.py` | T102 | - | `mcp_hub/models.py` | 🟢 | `[X]` |
| T108 | Adicionar campos `user_config` (JSONField), `api_key_vault_ref` (CharField), `preset_origin` (FK→McpPreset) ao `McpServerConnector` em `mcp_hub/models.py` | T102 | - | `mcp_hub/models.py` | 🟢 | `[X]` |
| T109 | Adicionar campo `health_status` (CharField) e `last_health_check` (DateTimeField) ao `McpServerConnector` | T108 | - | `mcp_hub/models.py` | 🟢 | `[X]` |
| T110 | Migration `0002_add_config_fields` para adicionar novos campos | T107, T108, T109 | - | `mcp_hub/migrations/0002_add_config_fields.py` | 🟢 | `[X]` |
| T111 | Remover `McpPreset` e `McpServerConnector` de `ferramentas/models.py` | T103 | - | `ferramentas/models.py` | 🟢 | `[X]` |
| T112 | Migration `ferramentas/0006_remove_mcp_models` para remover models antigos | T111 | - | `ferramentas/migrations/0006_remove_mcp_models.py` | 🟢 | `[X]` |
| T113 | Atualizar `AgentTemplate.mcp_servers` M2M para apontar para `"mcp_hub.McpServerConnector"` | T103 | - | `agente_runtime/models.py` | 🟢 | `[X]` |
| T114 | Migration `agente_runtime/0011_update_m2m_mcp` para atualizar M2M | T113 | - | `agente_runtime/migrations/0011_update_m2m_mcp.py` | 🟢 | `[X]` |

---

## Fase 3 — Seed e Services

| ID | Descricao | Dependencias | Paralelismo | Arquivo alvo | Confidencia | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T115 | Migrar `seed_mcp_presets.py` de `ferramentas/` para `mcp_hub/management/commands/` | T102 | - | `mcp_hub/management/commands/seed_mcp_presets.py` | 🟢 | `[X]` |
| T116 | Atualizar seed com `config_fields` para cada preset que requer API key | T115 | - | `mcp_hub/management/commands/seed_mcp_presets.py` | 🟢 | `[X]` |
| T117 | Implementar `McpCredentialService.salvar_credencial()` | T106 | - | `mcp_hub/services/credentials.py` | 🟢 | `[X]` |
| T118 | Implementar `McpCredentialService.obter_credencial()` | T117 | - | `mcp_hub/services/credentials.py` | 🟢 | `[X]` |
| T119 | Implementar `McpCredentialService.rotacionar_credencial()` | T118 | - | `mcp_hub/services/credentials.py` | 🟢 | `[X]` |
| T120 | Implementar `McpCredentialService.revogar_credencial()` | T119 | - | `mcp_hub/services/credentials.py` | 🟢 | `[X]` |
| T121 | Implementar `McpCredentialService.injetar_env_vars(connector)` | T120 | - | `mcp_hub/services/credentials.py` | 🟢 | `[X]` |
| T122 | Implementar `testar_conexao(connector)` em `mcp_hub/services/connector.py` (chama `list_tools`, retorna status + tools) | T105 | - | `mcp_hub/services/connector.py` | 🟢 | `[X]` |

---

## Fase 4 — Views e URLs

| ID | Descricao | Dependencias | Paralelismo | Arquivo alvo | Confidencia | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T123 | Criar `mcp_hub/forms.py` com `McpForm` (ModelForm) e `McpAtivarForm` (form dinamico) | T102 | - | `mcp_hub/forms.py` | 🟢 | `[X]` |
| T124 | Migrar views de `interface_no_code/views_mcp.py` para `mcp_hub/views.py` (mcp_lista, mcp_form, mcp_instalar_preset) | T103 | - | `mcp_hub/views.py` | 🟢 | `[X]` |
| T125 | Criar view `mcp_ativar_preset`: formulario dinamico baseado em `config_fields` | T124, T117 | - | `mcp_hub/views.py` | 🟢 | `[X]` |
| T126 | Criar view `mcp_testar_conexao` (AJAX): testa conexao e retorna JSON | T122 | - | `mcp_hub/views.py` | 🟢 | `[X]` |
| T127 | Criar view `mcp_toggle`: alterna `is_active` sem perder config | T124 | - | `mcp_hub/views.py` | 🟢 | `[X]` |
| T128 | Criar view `mcp_detalhe`: painel do MCP ativo com status, ferramentas, credenciais mascaradas | T124, T122 | - | `mcp_hub/views.py` | 🟢 | `[X]` |
| T129 | Criar view `mcp_rotacionar_credencial`: formulario para trocar API key | T119 | - | `mcp_hub/views.py` | 🟢 | `[X]` |
| T130 | Criar `mcp_hub/urls.py` com 8 rotas | T124-T129 | - | `mcp_hub/urls.py` | 🟢 | `[X]` |
| T131 | Atualizar `harness_base_pme/urls.py` para incluir `path("mcp/", include("mcp_hub.urls"))` | T130 | - | `harness_base_pme/urls.py` | 🟢 | `[X]` |
| T132 | Remover rotas MCP de `interface_no_code/urls.py` | T131 | - | `interface_no_code/urls.py` | 🟢 | `[X]` |
| T133 | Deletar `interface_no_code/views_mcp.py` (views migradas) | T132 | - | `interface_no_code/views_mcp.py` | 🟢 | `[X]` |
| T134 | Remover `McpForm` de `interface_no_code/forms.py` | T132 | - | `interface_no_code/forms.py` | 🟢 | `[X]` |

---

## Fase 5 — Templates

| ID | Descricao | Dependencias | Paralelismo | Arquivo alvo | Confidencia | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T135 | Criar `mcp_hub/templates/mcp_hub/` com base.html herdado | T101 | - | `mcp_hub/templates/` | 🟢 | `[X]` |
| T136 | Criar `mcp_lista.html` (migrado + badges de status + toggle) | T135, T124 | - | `mcp_hub/templates/mcp_hub/mcp_lista.html` | 🟢 | `[X]` |
| T137 | Criar `mcp_form.html` (migrado) para criar/editar connector manual | T135, T124 | - | `mcp_hub/templates/mcp_hub/mcp_form.html` | 🟢 | `[X]` |
| T138 | Criar `mcp_ativar.html` (novo): formulario dinamico de ativacao de preset | T135, T125 | - | `mcp_hub/templates/mcp_hub/mcp_ativar.html` | 🟢 | `[X]` |
| T139 | Criar `mcp_detalhe.html` (novo): painel do MCP ativo | T135, T128 | - | `mcp_hub/templates/mcp_hub/mcp_detalhe.html` | 🟢 | `[X]` |
| T140 | Mover templates MCP de `interface_no_code/templates/interface_no_code/mcp/` para `mcp_hub/templates/mcp_hub/` | T136-T139 | - | `mcp_hub/templates/` | 🟢 | `[X]` |
| T141 | Deletar templates MCP antigos de `interface_no_code/templates/interface_no_code/mcp/` | T140 | - | `interface_no_code/templates/interface_no_code/mcp/` | 🟢 | `[X]` |

---

## Fase 6 — Testes

| ID | Descricao | Dependencias | Paralelismo | Arquivo alvo | Confidencia | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T142 | Criar `mcp_hub/tests/__init__.py` e `conftest.py` com fixtures | T101 | - | `mcp_hub/tests/` | 🟢 | `[X]` |
| T143 | Testes de model: `McpPreset` com `config_fields`, `McpServerConnector` com novos campos | T110 | - | `mcp_hub/tests/test_models.py` | 🟢 | `[X]` |
| T144 | Testes de credenciais: salvar, obter, rotacionar, revogar via `McpCredentialService` | T121 | - | `mcp_hub/tests/test_credentials.py` | 🟢 | `[X]` |
| T145 | Testes de view: lista, form, ativar preset, toggle, detalhe, testar conexao | T124-T129 | - | `mcp_hub/tests/test_views.py` | 🟢 | `[X]` |
| T146 | Testes de seed: presets seedados com `config_fields`, total correto | T116 | `[//]` | `mcp_hub/tests/test_presets.py` | 🟢 | `[X]` |
| T147 | Testes de migracao: dados existentes preservados, M2M atualizado | T114 | - | `mcp_hub/tests/test_migration.py` | 🟢 | `[X]` |
| T148 | Rodar testes existentes (`ferramentas/tests/`, `interface_no_code/tests/`) para garantir retrocompatibilidade | T132-T134 | - | (todos) | 🟢 | `[X]` |
| T149 | Rodar suite completa: `pytest skills/tests/ billing_byok/tests/ interface_no_code/tests/ ferramentas/tests/ mcp_hub/tests/` | T142-T148 | - | (todos) | 🟢 | `[X]` |

---

## Fase 7 — Atualizacao de Referencias

| ID | Descricao | Dependencias | Paralelismo | Arquivo alvo | Confidencia | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T150 | Atualizar imports em `ferramentas/bridge_mcp.py` para `from mcp_hub.models import McpServerConnector` | T111 | - | `ferramentas/bridge_mcp.py` | 🟢 | `[X]` |
| T151 | Atualizar imports em `ferramentas/admin.py` (remover MCP admin) | T111 | - | `ferramentas/admin.py` | 🟢 | `[X]` |
| T152 | Atualizar imports em `interface_no_code/views_designer.py` para `from mcp_hub.models import McpServerConnector` | T111 | - | `interface_no_code/views_designer.py` | 🟢 | `[X]` |
| T153 | Atualizar imports em `interface_no_code/views_config.py` para `from mcp_hub.models import McpServerConnector` | T111 | - | `interface_no_code/views_config.py` | 🟢 | `[X]` |
| T154 | Atualizar imports em `interface_no_code/views.py` (wizard) para `from mcp_hub.models import McpServerConnector` | T111 | - | `interface_no_code/views.py` | 🟢 | `[X]` |
| T155 | Atualizar imports em `agente_runtime/ferramentas.py` para `from mcp_hub.models import McpServerConnector` | T113 | - | `agente_runtime/ferramentas.py` | 🟢 | `[X]` |
| T156 | Atualizar `ferramentas/tests/test_bridge_mcp.py` para importar de `mcp_hub.models` | T111 | - | `ferramentas/tests/test_bridge_mcp.py` | 🟢 | `[X]` |
| T157 | Atualizar `ferramentas/tests/test_mcp_presets.py` → mover para `mcp_hub/tests/` | T146 | - | `mcp_hub/tests/test_presets.py` | 🟢 | `[X]` |
| T158 | Atualizar `interface_no_code/test_gestao.py` para importar de `mcp_hub.models` | T111 | - | `interface_no_code/test_gestao.py` | 🟢 | `[X]` |
| T159 | Atualizar `admin.py` em `mcp_hub/` com registros para `McpPreset` e `McpServerConnector` | T103 | - | `mcp_hub/admin.py` | 🟢 | `[X]` |

---

## Dependencias entre Fases

```
Fase 1 (Setup) ─────────────────────────────────────────┐
  │                                                       │
  ├─ T101 → T102 → T103 ──────────────────────────────┐ │
  │            │                                       │ │
  │            ├─ T107, T108, T109 → T110 (Fase 2)    │ │
  │            │                                       │ │
  │            └─ T115 → T116 (Fase 3)                │ │
  │                                                    │ │
  ├─ T104 (settings)                                   │ │
  │                                                    │ │
  └─ T105 → T106 → T117-T121, T122 (Fase 3)          │ │
                                                       │ │
Fase 2 (Models) ───────────────────────────────────────┤
  │                                                    │ │
  ├─ T111 → T112 (ferramentas migration)               │ │
  ├─ T113 → T114 (agente_runtime migration)            │ │
  └─ T150-T159 (atualizar imports) ◄───────────────────┘ │
                                                         │
Fase 4 (Views) ◄─────────────────────────────────────────┘
  │
  ├─ T124 → T125, T126, T127, T128, T129 → T130
  ├─ T131 → T132 → T133, T134
  │
  └─ Fase 5 (Templates) ◄────────────────────────────────┐
       │                                                  │
       ├─ T135 → T136, T137, T138, T139 → T140 → T141   │
       │                                                  │
       └─ Fase 6 (Tests) ◄────────────────────────────────┘
            │
            └─ T142 → T143, T144, T145, T146, T147 → T148 → T149
```

---

## Verificacao

### Testes Automatizados
```powershell
# Testes novos do mcp_hub
& ".venv\Scripts\python.exe" -m pytest mcp_hub/tests/ --tb=short

# Testes existentes (devem continuar passando)
& ".venv\Scripts\python.exe" -m pytest ferramentas/tests/ interface_no_code/tests/ --tb=short

# Suite completa
& ".venv\Scripts\python.exe" -m pytest skills/tests/ billing_byok/tests/test_providers.py interface_no_code/tests/ ferramentas/tests/ mcp_hub/tests/ --tb=short
```

### Verificacao Manual
- Acessar `/mcp/` e verificar que a lista aparece corretamente
- Clicar "Ativar" em preset com API key → formulario limpo com so os campos necessarios
- Preencher e submeter → credencial vai para Vault
- Clicar "Testar conexao" → retorna ferramentas encontradas ou erro
- Verificar badge de status na lista (verde/vermelho/cinza)
- Toggle on/off → MCP desativa sem perder config
- Verificar que o designer de agente ainda lista MCPs instalados
- Verificar que agente pode ser criado com MCPs do `mcp_hub`
