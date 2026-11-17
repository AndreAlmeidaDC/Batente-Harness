# Actions: 006-a2a-hub

> Identificador: `006-a2a-hub`
> Data: `2026-08-22`
> Roadmap: `_reversa_forward/006-a2a-hub/roadmap.md`

## Resumo

| Métrica | Valor |
|---------|-------|
| Total de ações | 30 |
| Paralelizáveis (`[//]`) | 8 |
| Maior cadeia de dependência | 6 (T001→T002→T005→T008→T015→T020→T025) |

## Fase 1, Preparação

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T001 | Criar app a2a_hub/ com __init__.py, apps.py, admin.py | - | - | `a2a_hub/` | 🟢 | `[X]` |
| T002 | Criar a2a_hub/models.py com A2aAgentCard, A2aConnector, A2aDelegationLog | T001 | - | `a2a_hub/models.py` | 🟢 | `[X]` |
| T003 | Criar migration 0001_initial.py | T002 | - | `a2a_hub/migrations/0001_initial.py` | 🟢 | `[X]` |
| T004 | Registrar a2a_hub em INSTALLED_APPS | T001 | `[//]` | `harness_base_pme/settings/base.py` | 🟢 | `[X]` |
| T005 | Criar a2a_hub/urls.py com app_name="a2a_hub" e 8 rotas | T001 | - | `a2a_hub/urls.py` | 🟢 | `[X]` |
| T006 | Registrar path("a2a/", include("a2a_hub.urls")) na URL raiz | T005 | - | `harness_base_pme/urls.py` | 🟢 | `[X]` |
| T007 | Adicionar link "A2A Hub" na sidebar entre MCP Hub e Ferramentas | T001 | `[//]` | `interface_no_code/templates/base.html` | 🟢 | `[X]` |

## Fase 2, Testes

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T008 | Criar a2a_hub/tests/__init__.py e conftest.py com fixtures | T002 | - | `a2a_hub/tests/` | 🟢 | `[X]` |
| T009 | Testar models: A2aAgentCard (criacao, str, indexes, FK nullable) | T008 | `[//]` | `a2a_hub/tests/test_models.py` | 🟢 | `[X]` |
| T010 | Testar models: A2aConnector (criacao, unique_together, FK) | T008 | `[//]` | `a2a_hub/tests/test_models.py` | 🟢 | `[X]` |
| T011 | Testar models: A2aDelegationLog (criacao, str, indexes, duration_ms) | T008 | `[//]` | `a2a_hub/tests/test_models.py` | 🟢 | `[X]` |

## Fase 3, Núcleo

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T012 | Criar a2a_hub/forms.py com A2aAgentCardForm e A2aConnectorForm | T002 | - | `a2a_hub/forms.py` | 🟢 | `[X]` |
| T013 | Criar a2a_hub/views.py: a2a_lista (busca + filtros) | T005 | - | `a2a_hub/views.py` | 🟢 | `[X]` |
| T014 | Criar view a2a_form (criar/editar agent card) | T012, T013 | - | `a2a_hub/views.py` | 🟢 | `[X]` |
| T015 | Criar view a2a_detalhe (painel do agente com card, skills, status) | T013 | - | `a2a_hub/views.py` | 🟢 | `[X]` |
| T016 | Criar view a2a_toggle (ativar/desativar) | T013 | - | `a2a_hub/views.py` | 🟢 | `[X]` |
| T017 | Criar view a2a_testar (health check via a2a-sdk) | T015 | - | `a2a_hub/views.py` | 🟡 | `[X]` |
| T018 | Criar view a2a_importar (fetch Agent Card de URL externa) | T012 | - | `a2a_hub/views.py` | 🟢 | `[X]` |
| T019 | Criar a2a_hub/services/__init__.py | T001 | `[//]` | `a2a_hub/services/__init__.py` | 🟢 | `[X]` |
| T020 | Criar a2a_hub/services/bridge.py: delegar_tarefa(), consultar_task(), cancelar_task() | T019 | - | `a2a_hub/services/bridge.py` | 🟢 | `[X]` |
| T021 | Bridge: structured logging com [a2a] tag + time.monotonic() | T020 | - | `a2a_hub/services/bridge.py` | 🟢 | `[X]` |
| T022 | Bridge: retry com backoff (max 2) em falha de rede | T020 | - | `a2a_hub/services/bridge.py` | 🟡 | `[X]` |

## Fase 4, Integração

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T023 | Criar templates: a2a_lista.html | T013 | - | `a2a_hub/templates/a2a_hub/a2a_lista.html` | 🟢 | `[X]` |
| T024 | Criar templates: a2a_form.html | T014 | - | `a2a_hub/templates/a2a_hub/a2a_form.html` | 🟢 | `[X]` |
| T025 | Criar templates: a2a_detalhe.html | T015 | - | `a2a_hub/templates/a2a_hub/a2a_detalhe.html` | 🟢 | `[X]` |
| T026 | Testes de views: lista, form, detalhe, toggle, importar | T014, T015, T016, T018 | - | `a2a_hub/tests/test_views.py` | 🟢 | `[X]` |
| T027 | Testes de bridge: delegar_tarefa mock, logging, retry | T020, T021, T022 | - | `a2a_hub/tests/test_bridge.py` | 🟢 | `[X]` |

## Fase 5, Polimento

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T028 | Adicionar audit logging em todas as views (A2aDelegationLog) | T013-T018 | - | `a2a_hub/views.py` | 🟢 | `[X]` |
| T029 | Registrar A2aAgentCard, A2aConnector, A2aDelegationLog no admin | T002 | `[//]` | `a2a_hub/admin.py` | 🟢 | `[X]` |
| T030 | Rodar suite completa e verificar 0 regressions | T001-T029 | - | (todos) | 🟢 | `[X]` |

## Matriz de dependências

```
T001 → T002 → T003
  ├→ T004
  ├→ T005 → T006
  ├→ T007
  ├→ T008 → T009, T010, T011
  └→ T019 → T020 → T021 → T022

T002 → T012 → T014 → T024
  └→ T013 → T015 → T025
         ├→ T016
         ├→ T017
         └→ T018

T020 → T026, T027
T013-T018 → T028
T002 → T029
T001-T029 → T030
```

## Comando de execução

```bash
& ".venv\Scripts\python.exe" -m pytest a2a_hub/tests/ --tb=short
```
