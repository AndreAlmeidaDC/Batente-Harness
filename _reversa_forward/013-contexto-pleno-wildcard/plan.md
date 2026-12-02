# Plan — Feature 013: Contexto Pleno (wildcard `*`/`all`) no EpochDB

> Selo 🟡 PLANEJADO. Artefato do agente `reversa-plan`.

**Feature:** 013-contexto-pleno-wildcard
**Data:** 2026-12-01
**Base:** `_reversa_forward/013-contexto-pleno-wildcard/requirements.md`, `_reversa_forward/013-contexto-pleno-wildcard/roadmap.md`

---

## 1. Fases de execução

| Fase | Objetivo | Artefatos principais |
|------|----------|---------------------|
| F1 | Estender `servidor_multitenant.py` para wildcard `*`/`all` | `rag/services/servidor_multitenant.py` |
| F2 | Adicionar validação de isolamento por tenant no wildcard | `servidor_multitenant.py`, `cliente_epochdb.py` |
| F3 | Adicionar mecanismo de autorização por agente para contexto pleno | `servidor_multitenant.py` |
| F4 | Atualizar testes de isolamento e servidor | `rag/tests/test_servidor_multitenant.py`, `test_isolamento_tenant.py`, `test_cliente_epochdb.py` |
| F5 | Atualizar configuração e infraestrutura | `.env.example`, `.env.producao`, `scripts/smoke_release.sh` |
| F6 | Validar CI e Política de IA | `ruff check`, `pytest`, `makemigrations --check` |

---

## 2. Tarefas atômicas (T032 a T045)

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confiança | Status |
|----|-----------|--------------|-------------|--------------|-----------|--------|
| T032 | Adicionar suporte a `namespace=*` ou `namespace=all` no `processar()` do `EpochDBMultiTenantServer` | — | `[//]` | `rag/services/servidor_multitenant.py` | 🟡 | [ ] |
| T033 | Adicionar validação de allowlist por tenant antes de consultas com wildcard | T032 | — | `rag/services/servidor_multitenant.py` | 🟢 | [ ] |
| T034 | Adicionar retorno 403 para tentativas de wildcard cross-tenant | T033 | `[//]` | `rag/services/servidor_multitenant.py` | 🟢 | [ ] |
| T035 | Atualizar `cliente_epochdb.py` para permitir `namespace=*` ou `namespace=all` nos filtros | T032 | `[//]` | `rag/services/cliente_epochdb.py` | 🟢 | [ ] |
| T036 | Adicionar verificação de permissão de agente para contexto pleno (papel/role) | T033 | `[//]` | `rag/services/servidor_multitenant.py` | 🟡 | [ ] |
| T037 | Atualizar `test_servidor_multitenant.py` com testes de wildcard | T032, T033, T034 | `[//]` | `rag/tests/test_servidor_multitenant.py` | 🟡 | [ ] |
| T038 | Atualizar `test_isolamento_tenant.py` com testes de cross-tenant via wildcard | T034 | `[//]` | `rag/tests/test_isolamento_tenant.py` | 🟢 | [ ] |
| T039 | Atualizar `test_cliente_epochdb.py` com testes de namespace wildcard | T035 | `[//]` | `rag/tests/test_cliente_epochdb.py` | 🟢 | [ ] |
| T040 | Atualizar `.env.example` e `.env.producao` (sem novas variáveis necessárias para wildcard) | — | `[//]` | `.env.example`, `.env.producao` | 🟢 | [ ] |
| T041 | Validar `makemigrations --check` limpo | T036 | `[//]` | — | 🟢 | [ ] |
| T042 | Rodar `ruff check .` e `ruff format --check` limpos | T041 | `[//]` | — | 🟢 | [ ] |
| T043 | Rodar suíte de testes de isolamento (`pytest -q`) | T037, T038, T039 | — | — | 🟢 | [ ] |
| T044 | Validar `EpochDBMultiTenantServer` com wildcard via smoke release (se Docker disponível) | T040 | `[//]` | — | 🟢 | [ ] |
| T045 | Validar que Política de IA continua fail-closed (sem alteração nos guardrails) | T041 | `[//]` | `agente_runtime/grafo/politica_guardrails.py` | 🟢 | [ ] |

---

## 3. Impacto na Política de IA

- **Não altera o modelo `PoliticaIA`**
- **Não altera guardrails** em `agente_runtime/grafo/politica_guardrails.py`
- **Premissa 🟡:** O wildcard deve ser avaliado contra a seção LGPD da Política de IA quando agentes com contexto pleno acessarem dados sensíveis de múltiplos departamentos

---

## 4. Dúvidas registradas (não paradas — modo autônomo)

1. Qual mecanismo de autorização define quais agentes têm "contexto pleno"? → Premissa: definido por papel/permissão no tenant (fora do escopo técnico)
2. Wildcard na URL ou no corpo JSON? → Premissa: corpo JSON (metadados/filtros), consistente com o existente
3. `MAX_QUERY_K=50` por namespace ou no total? → Premissa: no total, alinhado com a feature 012

---

Gerado por /reversa-plan em 2026-12-01