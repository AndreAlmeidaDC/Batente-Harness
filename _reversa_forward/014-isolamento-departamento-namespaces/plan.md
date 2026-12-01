# Plan — Feature 014: Isolamento por Departamento (namespaces aninhados) no EpochDB

> Selo 🟡 PLANEJADO. Artefato do agente `reversa-plan`.

**Feature:** 014-isolamento-departamento-namespaces
**Data:** 2026-12-01
**Base:** `_reversa_forward/014-isolamento-departamento-namespaces/requirements.md`, `_reversa_forward/014-isolamento-departamento-namespaces/roadmap.md`

---

## 1. Fases de execução

| Fase | Objetivo | Artefatos principais |
|------|----------|---------------------|
| F1 | Estender `RegistroEpochDB` para namespaces aninhados | `rag/services/servidor_multitenant.py` |
| F2 | Adicionar validação de caminho de namespace contra o tenant | `servidor_multitenant.py` |
| F3 | Adicionar suporte a scoped API keys por departamento | `servidor_multitenant.py`, `cliente_epochdb.py` |
| F4 | Atualizar testes de isolamento por departamento | `rag/tests/test_isolamento.py`, `test_servidor_multitenant.py` |
| F5 | Validar CI e Política de IA | `ruff check`, `pytest`, `makemigrations --check` |

---

## 2. Tarefas atômicas (T046 a T061)

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confiança | Status |
|----|-----------|--------------|-------------|--------------|-----------|--------|
| T046 | Estender `RegistroEpochDB.obter()` para aceitar caminho aninhado (`tenant/departamento/setor`) | — | `[//]` | `rag/services/servidor_multitenant.py` | 🟡 | [ ] |
| T047 | Adicionar validação de caminho de namespace contra o tenant (prefixo do caminho deve ser o ID do tenant) | T046 | — | `rag/services/servidor_multitenant.py` | 🟢 | [ ] |
| T048 | Adicionar suporte a scoped API keys por departamento (chave restrita a folha ou sub-árvore) | T047 | `[//]` | `rag/services/servidor_multitenant.py` | 🟡 | [ ] |
| T049 | Atualizar `cliente_epochdb.py` para permitir namespace aninhado nos filtros | T046 | `[//]` | `rag/services/cliente_epochdb.py` | 🟢 | [ ] |
| T050 | Atualizar `test_isolamento.py` com testes de namespaces aninhados | T046, T047 | `[//]` | `rag/tests/test_isolamento.py` | 🟡 | [ ] |
| T051 | Atualizar `test_servidor_multitenant.py` com testes de caminho aninhado e scoped keys | T048 | `[//]` | `rag/tests/test_servidor_multitenant.py` | 🟢 | [ ] |
| T052 | Validar `makemigrations --check` limpo | T048 | `[//]` | — | 🟢 | [ ] |
| T053 | Rodar `ruff check .` e `ruff format --check` limpos | T052 | `[//]` | — | 🟢 | [ ] |
| T054 | Rodar suíte de testes de isolamento (`pytest -q`) | T050, T051 | — | — | 🟢 | [ ] |
| T055 | Validar `EpochDBMultiTenantServer` com namespaces aninhados via smoke release (se Docker) | T049 | `[//]` | — | 🟢 | [ ] |
| T056 | Validar que Política de IA continua fail-closed (sem alteração nos guardrails) | T052 | `[//]` | `agente_runtime/grafo/politica_guardrails.py` | 🟢 | [ ] |

---

## 3. Impacto na Política de IA

- **Não altera o modelo `PoliticaIA`**
- **Não altera guardrails** em `agente_runtime/grafo/politica_guardrails.py`
- **Premissa 🟡:** Namespaces aninhados reduzem o risco de vazamento de dados sensíveis entre departamentos, alinhado com a seção LGPD da Política de IA

---

## 4. Dúvidas registradas (não paradas — modo autônomo)

1. Como os departamentos são mapeados para caminhos de namespace aninhado? → Premissa: definido por configuração do tenant (fora do escopo técnico)
2. Scoped API key no header `X-Tenant` ou novo header? → Premissa: no corpo da requisição, nos metadados/filtros
3. Validação de caminho no servidor ou no cliente? → Premissa: no servidor (`EpochDBMultiTenantServer`)

---

Gerado por /reversa-plan em 2026-12-01