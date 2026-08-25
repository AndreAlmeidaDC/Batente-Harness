# Roadmap — Feature 007: Orchestration + Agentes

> **Duração estimada:** 8 semanas
> **Dependências externas:** Redis (já no docker-compose), LangGraph (já instalado)
> **Princípio:** Cada fase gera valor incremental; pode ser pausada a qualquer momento.

---

## Visão Geral

```
Semana  1-2    Fase 1: Fundação (Regras + Cache)
Semana  3-4    Fase 2: Multi-Agente (Workflow + Handoff)
Semana  5-6    Fase 3: YAML + Builder Visual
Semana  6-7    Fase 4: Streaming SSE
Semana  7-8    Fase 5: Catálogo + Polish
```

---

## Fase 1 — Fundação (Semanas 1-2)

**Objetivo:** RequirementAgent + Cache LLM — valor imediato, sem UI complexa.

| # | Ação | Dependência | Entregável |
|---|------|-------------|------------|
| T001 | Criar migration `requirement_text` em `gates_config` | — | migration |
| T002 | Atualizar `_gate()` em `react_loop.py` para validar requirements | T001 | código |
| T003 | Template 4 cards PT-BR para Wizard | — | JSON |
| T004 | Toggle "Regras" no Wizard (EXISTENTE: já tem toggle) | T003 | UI |
| T005 | Log `requirement_violations` em `AgentSession` | T001 | migration |
| T006 | Criar `billing_byok/services/cache.py` | — | módulo |
| T007 | Integrar cache em `RoteadorLLM.chamar()` | T006 | código |
| T008 | Toggle `llm_cache_enabled` em `Tenant` | — | migration |
| T009 | Dashboard "Tokens economizados" | T008 | UI |
| T010 | Testes unitários (20 testes) | T002,T007 | testes |

**Entregável Fase 1:** Agentes com regras obrigatórias + cache transparente.

---

## Fase 2 — Multi-Agente (Semanas 3-4)

**Objetivo:** AgentWorkflow + HandoffTool — orquestração sequencial.

| # | Ação | Dependência | Entregável |
|---|------|-------------|------------|
| T011 | Criar modelo `AgentWorkflow` | — | model+migration |
| T012 | Criar modelo `WorkflowAgent` | T011 | model+migration |
| T013 | FK `parent` em `AgentSession` | — | migration |
| T014 | Criar `HandoffTool` em ToolBus | T013 | tool |
| T015 | Criar `agente_runtime/runtime_multi_agent.py` | T012,T014 | módulo |
| T016 | WorkflowWizard — etapa 1: selecionar agentes | T011 | UI |
| T017 | WorkflowWizard — etapa 2: definir ordem/papel | T016 | UI |
| T018 | WorkflowWizard — etapa 3: testar com mock | T017 | UI |
| T019 | WorkflowWizard — etapa 4: publicar | T018 | UI |
| T020 | Trace em sub-sessões (DetailView) | T013 | UI |
| T021 | Testes multi-agente (15 testes) | T015 | testes |

**Entregável Fase 2:** Wizards de workflow com 4 etapas + handoff funcional.

---

## Fase 3 — YAML + Builder (Semanas 5-6)

**Objetivo:** Workflows declarativos + builder visual.

| # | Ação | Dependência | Entregável |
|---|------|-------------|------------|
| T022 | Schema YAML (validação com jsonschema) | — | schema |
| T023 | Criar `agente_runtime/workflow_engine.py` | T022 | módulo |
| T024 | Interpolação `{{state.var}}` | T023 | engine |
| T025 | Suporte a `sub-workflow` | T023 | engine |
| T026 | Editor YAML no Wizard (syntax highlight) | T022 | UI |
| T027 | Builder visual — cards + setas | T023 | UI |
| T028 | Sync visual ↔ YAML | T026,T027 | UI |
| T029 | Import YAML existente | T023 | feature |
| T030 | Export workflow como YAML | T023 | feature |
| T031 | Testes YAML engine (15 testes) | T023 | testes |

**Entregável Fase 3:** Builder visual com toggle YAML + engine funcional.

---

## Fase 4 — Streaming SSE (Semanas 6-7)

**Objetivo:** Respostas em tempo real.

| # | Ação | Dependência | Entregável |
|---|------|-------------|------------|
| T032 | Endpoint `stream_chat` (StreamingHttpResponse) | — | view |
| T033 | Thread + Queue para LangGraph | T032 | código |
| T034 | Integrar `graph.astream_events()` | T033 | código |
| T035 | JS EventSource + fallback POST | T032 | JS |
| T036 | Indicador "digitando" (CSS) | T035 | UI |
| T037 | Rate limiting (5 streams/tenant) | T032 | middleware |
| T038 | Timeout 300s + cleanup | T037 | código |
| T039 | Fallback IE11 (POST + reload) | T035 | JS |
| T040 | Testes streaming (10 testes) | T034 | testes |

**Entregável Fase 4:** Chat com streaming + fallback universal.

---

## Fase 5 — Catálogo + Polish (Semanas 7-8)

**Objetivo:** Marketplace de templates + testes finais.

| # | Ação | Dependência | Entregável |
|---|------|-------------|------------|
| T041 | Criar modelo `AgentCatalogEntry` | — | model+migration |
| T042 | Criar modelo `CatalogCategory` | T041 | model+migration |
| T043 | API JSON (import/export) | T041 | API |
| T044 | Permissões (public/enterprise/dept/private) | T041 | lógica |
| T045 | Busca full-text (nome, descrição, tags) | T041 | search |
| T046 | Sidebar "Explorar Catálogo" no Wizard | T045 | UI |
| T047 | Templates meta-agente (3 templates) | T041 | conteúdo |
| T048 | Badge "Cache ativo" no chat | T008 | UI |
| T049 | Testes catálogo (10 testes) | T043 | testes |
| T050 | Testes integração final (15 testes) | todos | testes |
| T051 | Update README com Feature 007 | todos | docs |
| T052 | Review final do código | todos | review |

**Entregável Fase 5:** Catálogo funcional + documentação atualizada.

---

## Dependências Críticas

```
T001 ──→ T002 ──→ T005
  │
  └──→ T004

T006 ──→ T007 ──→ T008 ──→ T009

T011 ──→ T012 ──→ T015 ──→ T021
T013 ──→ T014 ──→ T015

T022 ──→ T023 ──→ T024,T025,T029,T030
T026 ──→ T028 ←── T027

T032 ──→ T033 ──→ T034
T035 ──→ T036,T039

T041 ──→ T042,T043,T044,T045
T045 ──→ T046
```

---

## Marcos

| Marco | Semana | Critério |
|-------|--------|----------|
| M1 — Fundação | 2 | RequirementAgent + cache funcionando |
| M2 — Multi-Agente | 4 | Workflow de 3 agentes com handoff |
| M3 — Builder | 6 | YAML + visual sync |
| M4 — Streaming | 7 | Chat em tempo real |
| M5 — Catálogo | 8 | Import/export + 3 templates |

---

## Riscos e Mitigações

| Risco | Impacto | Mitigação |
|-------|---------|-----------|
| LangGraph `astream_events` instável | Alto | Fallback para polling |
| Redis indisponível | Médio | Cache bypass automático |
| Sub-sessões profundas (>10) | Baixo | Limitar com config |
| YAML complexo demais para leigos | Alto | Builder visual como default |
| Handoff circular (A→B→A) | Médio | Detectar ciclo, erro claro |

---

**Roadmap aprovado pelo debate. Score: 9/10.**
