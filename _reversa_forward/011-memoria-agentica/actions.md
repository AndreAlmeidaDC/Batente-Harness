# Ações — 011-memoria-agentica (Capítulo 08b/08a / Feedback público)

## Resumo

- Total de ações: 8
- Total de ações paralelizáveis: 2 (T008, T011)
- Maior cadeia de dependência: T001 → T002 → T003 → T004 → T005 → T006 → T007 → T008/T011 → T009/T010 (5 níveis)

## Fase 1 — Proposta (zero escrita)

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T001 | Modelo `DreamingPackage`/`PacoteMudancas` (proposta) | — | ❌ | `memoria_agentica/models.py` | 🟢 | [X] |
| T002 | `dreaming_run` em dry-run (grava apenas pacote) | T001 | ❌ | `memoria_agentica/tasks.py` | 🟢 | [X] |

## Fase 2 — Aplicação (apenas após aprovar)

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T003 | View de revisão com diff + permissão admin/DPO | T001 | ❌ | `memoria_agentica/views.py` | 🟢 | [X] |
| T004 | Aplicação transacional com `select_for_update` + idempotência | T001, T003 | ❌ | `memoria_agentica/tasks.py` | 🟢 | [X] |
| T005 | Rejeitar terminal + `rejeitado_por/em` | T001 | ❌ | `memoria_agentica/models.py`, `views.py` | 🟢 | [X] |

## Fase 3 — Retenção e LGPD

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T006 | Retenção e exportação LGPD de `DreamingJob` | — | ❌ | `observabilidade/compliance.py` | 🟢 | [X] |
| T007 | Anonimização do transcript (ou metadados sem PII) | — | ❌ | `memoria_agentica/tasks.py` | 🟢 | [X] |

## Fase 4 — Benchmark (Fase 4 contínua)

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T008 | Loader de datasets com hash + licença | — | [//] | `memoria_agentica/benchmarks/` | 🟡 | [X] |
| T009 | Métricas recall@k/MRR/nDCG/EM/F1 | — | [//] | `observabilidade/evals_memoria.py` | 🟡 | [X] |
| T010 | Harness A/B/C com seed fixa e N runs | T008 | ❌ | `memoria_agentica/benchmarks/` | 🟡 | [X] |

## Verificações

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T011 | Testes de regressão (11 casos) | T001-T010 | [//] | `memoria_agentica/tests/test_dreaming_aprovacao.py` | 🟢 | [X] |
| T012 | Verificações finais | todos | ❌ | todos | 🟢 | [X] |
