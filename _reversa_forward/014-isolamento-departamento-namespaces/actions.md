# Ações — Feature 014: Isolamento por Departamento (namespaces aninhados) no EpochDB

> Selo 🟡 PLANEJADO. Artefato do agente `reversa-to-do`.

**Feature:** 014-isolamento-departamento-namespaces
**Data:** 2026-12-01
**Base:** `_reversa_forward/014-isolamento-departamento-namespaces/plan.md`

---

## Resumo

- Total de ações: 11
- Total de ações paralelizáveis (`[//]`): 7
- Maior cadeia de dependência: T046 → T047 → T048 → T050 → T054 (5 ações sequenciais)

---

## Fase 1 — Núcleo: namespaces aninhados no servidor

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confiança | Status |
|----|-----------|--------------|-------------|--------------|-----------|--------|
| T046 | Estender `RegistroEpochDB.obter()` para aceitar caminho aninhado (`tenant/departamento/setor`) | — | `[//]` | `rag/services/servidor_multitenant.py` | 🟡 | [X] |
| T047 | Adicionar validação de caminho de namespace contra o tenant | T046 | — | `rag/services/servidor_multitenant.py` | 🟢 | [X] |
| T048 | Adicionar suporte a scoped API keys por departamento | T047 | `[//]` | `rag/services/servidor_multitenant.py` | 🟡 | [X] |

---

## Fase 2 — Cliente remoto

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confiança | Status |
|----|-----------|--------------|-------------|--------------|-----------|--------|
| T049 | Atualizar `cliente_epochdb.py` para permitir namespace aninhado nos filtros | T046 | `[//]` | `rag/services/cliente_epochdb.py` | 🟢 | [X] |

---

## Fase 3 — Testes de isolamento

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confiança | Status |
|----|-----------|--------------|-------------|--------------|-----------|--------|
| T050 | Atualizar `test_isolamento.py` com testes de namespaces aninhados | T046, T047 | `[//]` | `rag/tests/test_isolamento.py` | 🟡 | [ ] |
| T051 | Atualizar `test_servidor_multitenant.py` com testes de caminho aninhado e scoped keys | T048 | `[//]` | `rag/tests/test_servidor_multitenant.py` | 🟢 | [ ] |

---

## Fase 4 — Validação e CI

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confiança | Status |
|----|-----------|--------------|-------------|--------------|-----------|--------|
| T052 | Validar `makemigrations --check` limpo | T048 | `[//]` | — | 🟢 | [ ] |
| T053 | Rodar `ruff check .` e `ruff format --check` limpos | T052 | `[//]` | — | 🟢 | [ ] |
| T054 | Rodar suíte de testes de isolamento (`pytest -q`) | T050, T051 | — | — | 🟢 | [ ] |
| T055 | Validar `EpochDBMultiTenantServer` com namespaces aninhados via smoke release (se Docker) | T049 | `[//]` | — | 🟢 | [ ] |
| T056 | Validar que Política de IA continua fail-closed (sem alteração nos guardrails) | T052 | `[//]` | `agente_runtime/grafo/politica_guardrails.py` | 🟢 | [ ] |

---

## Observações

- T046, T047, T048 formam a cadeia crítica (servidor + registro)
- T049 (cliente) é independente de T047/T048, depende apenas de T046
- T054 bloqueada se `uv sync` não instalar EpochDB 1.14.2 no venv
- T055 bloqueada se Docker não estiver disponível

---

Gerado por /reversa-to-do em 2026-12-01