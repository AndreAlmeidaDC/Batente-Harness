# Plan — Feature 015: Adaptive Query no EpochDB

> Selo 🟡 PLANEJADO. Artefato do agente `reversa-plan`.

**Feature:** 015-adaptive-query
**Data:** 2026-12-01
**Base:** `_reversa_forward/015-adaptive-query/requirements.md`, `_reversa_forward/015-adaptive-query/roadmap.md`

---

## 1. Fases de execução

| Fase | Objetivo | Artefatos principais |
|------|----------|---------------------|
| F1 | Expor rota `/adaptive_query` no `EpochDBMultiTenantServer` | `rag/services/servidor_multitenant.py` |
| F2 | Adicionar suporte a adaptive query no `cliente_epochdb.py` | `rag/services/cliente_epochdb.py` |
| F3 | Integrar adaptive query no `RecuperadorRagEpochDB` (opcional) | `rag/services/recuperador_epochdb.py` |
| F4 | Atualizar testes de adaptive query | `rag/tests/test_servidor_multitenant.py` |
| F5 | Validar CI | `ruff check`, `pytest`, `makemigrations --check` |

---

## 2. Tarefas atômicas (T062 a T073)

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confiança | Status |
|----|-----------|--------------|-------------|--------------|-----------|--------|
| T062 | Expor rota `/adaptive_query` no `processar()` do `EpochDBMultiTenantServer` | — | `[//]` | `rag/services/servidor_multitenant.py` | 🟡 | [ ] |
| T063 | Validar isolamento por tenant no adaptive query | T062 | `[//]` | `rag/services/servidor_multitenant.py` | 🟢 | [ ] |
| T064 | Adicionar método `buscar_adaptativo()` no `cliente_epochdb.py` | T062 | `[//]` | `rag/services/cliente_epochdb.py` | 🟢 | [ ] |
| T065 | Integrar adaptive query como estratégia opcional no `recuperador_epochdb.py` | T062 | `[//]` | `rag/services/recuperador_epochdb.py` | 🟡 | [ ] |
| T066 | Atualizar `test_servidor_multitenant.py` com testes de adaptive query | T062, T063 | `[//]` | `rag/tests/test_servidor_multitenant.py` | 🟡 | [ ] |
| T067 | Validar `makemigrations --check` limpo | T064 | `[//]` | — | 🟢 | [ ] |
| T068 | Rodar `ruff check .` e `ruff format --check` limpos | T067 | `[//]` | — | 🟢 | [ ] |
| T069 | Rodar suíte de testes de adaptive query (`pytest -q`) | T066 | — | — | 🟢 | [ ] |
| T070 | Validar `EpochDBMultiTenantServer` com adaptive query via smoke release (se Docker) | T064 | `[//]` | — | 🟢 | [ ] |
| T071 | Validar que Política de IA continua fail-closed (sem alteração nos guardrails) | T067 | `[//]` | `agente_runtime/grafo/politica_guardrails.py` | 🟢 | [ ] |

---

## 3. Impacto na Política de IA

- **Não altera o modelo `PoliticaIA`**
- **Não altera guardrails** em `agente_runtime/grafo/politica_guardrails.py`
- Adaptive query não expõe dados além do acesso do agente; sem impacto direto na Política de IA

---

## 4. Dúvidas registradas (não paradas — modo autônomo)

1. O `AdaptiveRouter` requer um modelo de extração próprio? → Premissa: verificar compatibilidade com embedder remoto B2
2. O adaptive query substitui completamente o `RecuperadorRagEpochDB` ou é opcional? → Premissa: opcional, estratégia adicional
3. O `context_window` é passado pelo cliente ou calculado automaticamente? → Premissa: passado pelo cliente

---

Gerado por /reversa-plan em 2026-12-01