# Actions: 005-mcp-hub-leigo

> Identificador: `005-mcp-hub-leigo`
> Data: `2026-08-22`
> Roadmap: `_reversa_forward/005-mcp-hub-leigo/roadmap.md`

## Resumo

| Métrica | Valor |
|---------|-------|
| Total de ações | 15 |
| Paralelizáveis (`[//]`) | 5 |
| Maior cadeia de dependência | 4 (T001→T002→T005→T006→T011→T012) |

## Fase 1, Preparação

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T001 | Criar model McpActivationLog em mcp_hub/models.py (campos: employee FK, preset FK, connector_id UUID, metodo choices, message_text, created_at) | - | `[//]` | `mcp_hub/models.py` | 🟢 | `[X]` |
| T002 | Criar migration 0002_mcpactivationlog.py com índices [preset, metodo] e [created_at] | T001 | - | `mcp_hub/migrations/0002_mcpactivationlog.py` | 🟢 | `[X]` |
| T003 | Atualizar seed_mcp_presets.py: adicionar config_fields com help_text e obtention_url para 26 presets que requerem API key | - | `[//]` | `mcp_hub/management/commands/seed_mcp_presets.py` | 🟢 | `[X]` |

## Fase 2, Testes

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T004 | Criar testes para McpActivationLog: criação, str, índices, FK nullable | T001 | `[//]` | `mcp_hub/tests/test_activation_log.py` | 🟢 | `[X]` |
| T005 | Criar testes para copilot na lista: identificação LLM, fallback busca por nome, preview, audit log | T003 | - | `mcp_hub/tests/test_copilot.py` | 🟡 | `[X]` |
| T006 | Criar testes para obtention_url: renderização no template mcp_ativar, link clicável | T003 | - | `mcp_hub/tests/test_obtention_url.py` | 🟢 | `[X]` |

## Fase 3, Núcleo

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T007 | Atualizar schema de config_fields em mcp_hub/forms.py: suportar obtention_url e obtention_label | T003 | - | `mcp_hub/forms.py` | 🟢 | `[X]` |
| T008 | Atualizar template mcp_ativar.html: renderizar obtention_url como link clicável abaixo do help_text | T007 | - | `mcp_hub/templates/mcp_hub/mcp_ativar.html` | 🟢 | `[X]` |
| T009 | Atualizar mcp_lista view: detectar linguagem natural, chamar LLM para identificar preset, renderizar preview inline | T003 | - | `mcp_hub/views.py` | 🟡 | `[X]` |
| T010 | Atualizar template mcp_lista.html: campo de busca com suporte a linguagem natural e preview do copilot | T009 | - | `mcp_hub/templates/mcp_hub/mcp_lista.html` | 🟡 | `[X]` |
| T011 | Adicionar audit log nas views mcp_instalar_preset e mcp_ativar_preset: criar McpActivationLog com metodo=wizard | T002 | - | `mcp_hub/views.py` | 🟢 | `[X]` |

## Fase 4, Integração

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T012 | Traduzir terminologia nos templates mcp_hub: "Aplicativo local (STDIO)", "Servidor na nuvem (SSE)", "Conector (MCP)" | T008 | - | `mcp_hub/templates/mcp_hub/*.html` | 🟢 | `[X]` |
| T013 | Atualizar sidebar em base.html: "MCP" → "MCP Hub" | T012 | `[//]` | `interface_no_code/templates/base.html` | 🟢 | `[X]` |
| T014 | Atualizar admin.py: registrar McpActivationLog com list_display, filters, search | T002 | `[//]` | `mcp_hub/admin.py` | 🟢 | `[X]` |

## Fase 5, Polimento

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T015 | Rodar suite completa de testes (125+) e corrigir qualquer regressão | T014 | - | `mcp_hub/tests/` | 🟢 | `[X]` |

## Notas de execução

Nenhuma nota de execução no momento.

## Histórico de alterações

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-08-22 | Versão inicial gerada por `/reversa-to-do` | reversa |
