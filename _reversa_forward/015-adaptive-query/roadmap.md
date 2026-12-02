# Roadmap — Feature 015: Adaptive Query no EpochDB

> Selo 🟡 PLANEJADO. Artefato do agente `reversa-plan`.

**Feature:** 015-adaptive-query
**Data:** 2026-12-01
**Base:** `_reversa_forward/015-adaptive-query/requirements.md`, `_reversa_sdd/prd.md`, `_reversa_sdd/sdd/`

---

## 1. Visão geral

Implementar suporte a `/adaptive_query` no `EpochDBMultiTenantServer`, permitindo que o EpochDB 1.14.2 escolha automaticamente a melhor estratégia de recuperação (vetorial, grafo, BM25, híbrido) para cada consulta, via `AdaptiveRouter`.

A feature depende da feature 013 (wildcard já implementado). O `AdaptiveRouter` está disponível no EpochDB 1.14.2 via `EpochDB.adaptive_query()`.

---

## 2. Fases de implementação

| Fase | Objetivo | Artefatos | Critério de saída |
|------|----------|-----------|-------------------|
| **F1** | Expor rota `/adaptive_query` no `EpochDBMultiTenantServer` | `rag/services/servidor_multitenant.py` | Rota responde com resultado roteado pelo AdaptiveRouter |
| **F2** | Adicionar suporte a adaptive query no `cliente_epochdb.py` | `rag/services/cliente_epochdb.py` | Cliente envia consulta para `/adaptive_query` |
| **F3** | Integrar adaptive query no `RecuperadorRagEpochDB` (opcional) | `rag/services/recuperador_epochdb.py` | Recuperador pode delegar escolha de estratégia para o EpochDB |
| **F4** | Atualizar testes de adaptive query | `rag/tests/test_servidor_multitenant.py` | 100% dos testes verdes em modo embarcado |
| **F5** | Validar CI | `ruff check`, `pytest`, `makemigrations --check` | CI verde |

---

## 3. Impacto na Política de IA (avaliação prévia)

### O que NÃO muda nesta feature
- Não são adicionados campos ao modelo `PoliticaIA`
- Não são alterados os guardrails em `agente_runtime/grafo/politica_guardrails.py`
- O `PoliticaIAGateMiddleware` continua exigindo política publicada

### O que precisa ser avaliado contra a Política de IA

| Recurso | Impacto potencial | Ação necessária |
|---------|-------------------|-----------------|
| **Adaptive Query** | Estratégia de busca escolhida pelo EpochDB; não expõe dados além do acesso do agente | Sem impacto direto na Política de IA |

---

## 4. Riscos e mitigações

| Risco | Probabilidade | Impacto | Mitigação |
|-------|---------------|---------|-----------|
| `AdaptiveRouter` requer modelo de extração próprio | Média | Médio | Verificar compatibilidade com embedder remoto B2 do Harness |
| Adaptive query retorna resultado inesperado | Baixa | Médio | Manter fallback para busca vetorial direta |

---

## 5. Dependências externas

- **EpochDB 1.14.2** (instalado na feature 012) — `AdaptiveRouter` e `adaptive_query()`
- **Dependências transitórias**: já resolvidas na feature 012
- **Docker**: serviço `epochdb` na mesma imagem do app (feature 012)
- **CI/CD**: GitHub Actions com `uv sync --frozen`, `ruff check`, `pytest`, `makemigrations --check`

---

## 6. Critérios de aceitação (DoD)

- [ ] Rota `/adaptive_query` exposta no `EpochDBMultiTenantServer`
- [ ] Isolamento por tenant preservado em consultas adaptativas
- [ ] Recuperador pode usar adaptive query como estratégia opcional
- [ ] Testes de adaptive query passam (100% verde)
- [ ] `makemigrations --check` limpo
- [ ] `ruff check .` e `ruff format --check` limpos

---

## 7. Cronograma sugerido

| Semana | Atividade |
|--------|-----------|
| 1 | F1-F2: expor `/adaptive_query` no servidor + suporte no cliente |
| 2 | F3-F4: integrar no recuperador + testes |
| 3 | F5: validação CI |

---

Gerado por /reversa-plan em 2026-12-01