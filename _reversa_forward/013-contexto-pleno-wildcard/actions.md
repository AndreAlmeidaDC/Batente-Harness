# Ações — Feature 013: Contexto Pleno (wildcard `*`/`all`) no EpochDB

> Selo 🟡 PLANEJADO. Artefato do agente `reversa-to-do`.

**Feature:** 013-contexto-pleno-wildcard
**Data:** 2026-12-01
**Base:** `_reversa_forward/013-contexto-pleno-wildcard/plan.md`

---

## Resumo

- Total de ações: 14
- Total de ações paralelizáveis (`[//]`): 8
- Maior cadeia de dependência: T032 → T033 → T034 → T036 → T037 → T043 (6 ações sequenciais)

---

## Fase 1 — Núcleo: wildcard no servidor multi-tenant

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confiança | Status |
|----|-----------|--------------|-------------|--------------|-----------|--------|
| T032 | Adicionar suporte a `namespace=*` ou `namespace=all` no `processar()` do `EpochDBMultiTenantServer` | — | `[//]` | `rag/services/servidor_multitenant.py` | 🟡 | [X] |
| T033 | Adicionar validação de allowlist por tenant antes de consultas com wildcard | T032 | — | `rag/services/servidor_multitenant.py` | 🟢 | [X] |
| T034 | Adicionar retorno 403 para tentativas de wildcard cross-tenant | T033 | `[//]` | `rag/services/servidor_multitenant.py` | 🟢 | [X] |

---

## Fase 2 — Cliente remoto e autorização

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confiança | Status |
|----|-----------|--------------|-------------|--------------|-----------|--------|
| T035 | Atualizar `cliente_epochdb.py` para permitir `namespace=*` ou `namespace=all` nos filtros | T032 | `[//]` | `rag/services/cliente_epochdb.py` | 🟢 | [X] |
| T036 | Adicionar verificação de permissão de agente para contexto pleno (papel/role) | T033 | `[//]` | `rag/services/servidor_multitenant.py` | 🟡 | [X] |

---

## Fase 3 — Testes de isolamento

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confiança | Status |
|----|-----------|--------------|-------------|--------------|-----------|--------|
| T037 | Atualizar `test_servidor_multitenant.py` com testes de wildcard | T032, T033, T034 | `[//]` | `rag/tests/test_servidor_multitenant.py` | 🟡 | [X] |
| T038 | Atualizar `test_isolamento_tenant.py` com testes de cross-tenant via wildcard | T034 | `[//]` | `rag/tests/test_isolamento_tenant.py` | 🟢 | [X] |
| T039 | Atualizar `test_cliente_epochdb.py` com testes de namespace wildcard | T035 | `[//]` | `rag/tests/test_cliente_epochdb.py` | 🟢 | [X] |

---

## Fase 4 — Configuração e infraestrutura

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confiança | Status |
|----|-----------|--------------|-------------|--------------|-----------|--------|
| T040 | Atualizar `.env.example` e `.env.producao` (sem novas variáveis necessárias para wildcard) | — | `[//]` | `.env.example`, `.env.producao` | 🟢 | [X] |

---

## Fase 5 — Validação e CI

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confiança | Status |
|----|-----------|--------------|-------------|--------------|-----------|--------|
| T041 | Validar `makemigrations --check` limpo | T036 | `[//]` | — | 🟢 | [X] |
| T042 | Rodar `ruff check .` e `ruff format --check` limpos | T041 | `[//]` | — | 🟢 | [X] |
| T043 | Rodar suíte de testes de isolamento (`pytest -q`) | T037, T038, T039 | — | — | 🟢 | [ ] |
| T044 | Validar `EpochDBMultiTenantServer` com wildcard via smoke release (se Docker disponível) | T040 | `[//]` | — | 🟢 | [ ] |
| T045 | Validar que Política de IA continua fail-closed (sem alteração nos guardrails) | T041 | `[//]` | `agente_runtime/grafo/politica_guardrails.py` | 🟢 | [X] |

---

## Observações

- T032, T033, T034 formam a cadeia crítica do wildcard (servidor)
- T036 (autorização por agente) depende de T033 (allowlist por tenant) — premissa de negócio definida fora do escopo técnico
- T044 bloqueada se Docker não estiver disponível
- T043 bloqueada se `uv sync` não instalar EpochDB 1.14.2 no venv

---

Gerado por /reversa-to-do em 2026-12-01