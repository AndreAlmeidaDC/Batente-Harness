# Ações — Feature 015: Adaptive Query no EpochDB

> Selo 🟡 PLANEJADO. Artefato do agente `reversa-to-do`.

**Feature:** 015-adaptive-query
**Data:** 2026-12-01
**Base:** `_reversa_forward/015-adaptive-query/plan.md`

---

## Resumo

- Total de ações: 10
- Total de ações paralelizáveis (`[//]`): 7
- Maior cadeia de dependência: T062 → T063 → T066 → T069 (4 ações sequenciais)

---

## Fase 1 — Núcleo: rota `/adaptive_query`

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confiança | Status |
|----|-----------|--------------|-------------|--------------|-----------|--------|
| T062 | Expor rota `/adaptive_query` no `processar()` do `EpochDBMultiTenantServer` | — | `[//]` | `rag/services/servidor_multitenant.py` | 🟡 | [X] |
| T063 | Validar isolamento por tenant no adaptive query | T062 | `[//]` | `rag/services/servidor_multitenant.py` | 🟢 | [X] |

---

## Fase 2 — Cliente remoto

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confiança | Status |
|----|-----------|--------------|-------------|--------------|-----------|--------|
| T064 | Adicionar método `buscar_adaptativo()` no `cliente_epochdb.py` | T062 | `[//]` | `rag/services/cliente_epochdb.py` | 🟢 | [X] |

---

## Fase 3 — Integração no recuperador

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confiança | Status |
|----|-----------|--------------|-------------|--------------|-----------|--------|
| T065 | Integrar adaptive query como estratégia opcional no `recuperador_epochdb.py` | T062 | `[//]` | `rag/services/recuperador_epochdb.py` | 🟡 | [X] |

---

## Fase 4 — Testes

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confiança | Status |
|----|-----------|--------------|-------------|--------------|-----------|--------|
| T066 | Atualizar `test_servidor_multitenant.py` com testes de adaptive query | T062, T063 | `[//]` | `rag/tests/test_servidor_multitenant.py` | 🟡 | [ ] |

---

## Fase 5 — Validação e CI

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confiança | Status |
|----|-----------|--------------|-------------|--------------|-----------|--------|
| T067 | Validar `makemigrations --check` limpo | T064 | `[//]` | — | 🟢 | [ ] |
| T068 | Rodar `ruff check .` e `ruff format --check` limpos | T067 | `[//]` | — | 🟢 | [ ] |
| T069 | Rodar suíte de testes de adaptive query (`pytest -q`) | T066 | — | — | 🟢 | [ ] |
| T070 | Validar `EpochDBMultiTenantServer` com adaptive query via smoke release (se Docker) | T064 | `[//]` | — | 🟢 | [ ] |
| T071 | Validar que Política de IA continua fail-closed (sem alteração nos guardrails) | T067 | `[//]` | `agente_runtime/grafo/politica_guardrails.py` | 🟢 | [ ] |

---

## Observações

- T062, T063, T066 formam a cadeia crítica (servidor + teste)
- T064 (cliente) e T065 (recuperador) são independentes
- T069 bloqueada se `uv sync` não instalar EpochDB 1.14.2 no venv
- T070 bloqueada se Docker não estiver disponível

---

Gerado por /reversa-to-do em 2026-12-01