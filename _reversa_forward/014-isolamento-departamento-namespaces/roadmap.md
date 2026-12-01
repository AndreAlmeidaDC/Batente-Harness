# Roadmap — Feature 014: Isolamento por Departamento (namespaces aninhados) no EpochDB

> Selo 🟡 PLANEJADO. Artefato do agente `reversa-plan`.

**Feature:** 014-isolamento-departamento-namespaces
**Data:** 2026-12-01
**Base:** `_reversa_forward/014-isolamento-departamento-namespaces/requirements.md`, `_reversa_sdd/prd.md`, `_reversa_sdd/sdd/`

---

## 1. Visão geral

Estender o `EpochDBMultiTenantServer` e o `RegistroEpochDB` para suportar namespaces aninhados (`tenant/departamento/setor`), permitindo isolamento RBAC granular dentro de uma mesma PME. Cada departamento acessa apenas seus próprios dados, com scoped API keys que negam acesso a partições não autorizadas (403).

A feature depende da feature 013 (wildcard já implementado). O EpochDB 1.14.2 suporta namespaces aninhados nativamente; o wrapper Harness precisa ser estendido para expor esse recurso.

---

## 2. Fases de implementação

| Fase | Objetivo | Artefatos | Critério de saída |
|------|----------|-----------|-------------------|
| **F1** | Estender `RegistroEpochDB` para namespaces aninhados | `rag/services/servidor_multitenant.py` | Instância criada por caminho aninhado (`tenant/departamento/setor`) |
| **F2** | Adicionar validação de caminho de namespace contra o tenant | `servidor_multitenant.py` | Caminho que não pertence ao tenant é rejeitado |
| **F3** | Adicionar suporte a scoped API keys por departamento | `servidor_multitenant.py`, `cliente_epochdb.py` | Chave restrita a folha ou sub-árvore retorna 403 fora do escopo |
| **F4** | Atualizar testes de isolamento por departamento | `rag/tests/test_isolamento.py`, `test_servidor_multitenant.py` | 100% dos testes verdes em modo embarcado |
| **F5** | Validar CI e Política de IA | `ruff check`, `pytest`, `makemigrations --check` | CI verde; Política de IA não alterada |

---

## 3. Impacto na Política de IA (avaliação prévia)

### O que NÃO muda nesta feature
- Não são adicionados campos ao modelo `PoliticaIA`
- Não são alterados os guardrails em `agente_runtime/grafo/politica_guardrails.py`
- O `PoliticaIAGateMiddleware` continua exigindo política publicada

### O que precisa ser avaliado contra a Política de IA

| Recurso | Impacto potencial | Ação necessária |
|---------|-------------------|-----------------|
| **Namespaces aninhados** (isolamento por depto) | Sub-namespaces precisam de validação de que não cruzam fronteira do tenant | Não exige mudança na Política de IA, mas `EpochDBMultiTenantServer` precisa validar rigorosamente |
| **Scoped API keys** | Chave restrita a folha específica pode limitar acesso excessivo | Revisar seção conformidade (nível de risco PL 2338) |

---

## 4. Riscos e mitigações

| Risco | Probabilidade | Impacto | Mitigação |
|-------|---------------|---------|-----------|
| Vazamento de dados entre departamentos via namespace aninhado | Baixa | Crítico | Validação de caminho de namespace contra o tenant antes de qualquer consulta |
| Agente acessando departamento não autorizado | Média | Alto | Verificação de permissão no nível da aplicação (scoped API key) |
| Caminho de namespace malformado | Média | Médio | Validação de formato do caminho antes de passar ao EpochDB |

---

## 5. Dependências externas

- **EpochDB 1.14.2** (instalado na feature 012) — suporte nativo a namespaces aninhados
- **Dependências transitórias**: já resolvidas na feature 012
- **Docker**: serviço `epochdb` na mesma imagem do app (feature 012)
- **CI/CD**: GitHub Actions com `uv sync --frozen`, `ruff check`, `pytest`, `makemigrations --check`

---

## 6. Critérios de aceitação (DoD)

- [ ] `EpochDBMultiTenantServer` aceita namespaces aninhados (`tenant/departamento/setor`)
- [ ] Departamento A não acessa dados do departamento B
- [ ] Scoped API keys retornam 403 para partições não autorizadas
- [ ] Caminho de namespace validado contra o tenant
- [ ] Testes de isolamento passam (100% verde)
- [ ] `makemigrations --check` limpo
- [ ] `ruff check .` e `ruff format --check` limpos
- [ ] Política de IA do tenant continua funcionando (fail-closed sem alteração)

---

## 7. Cronograma sugerido

| Semana | Atividade |
|--------|-----------|
| 1 | F1-F2: estender RegistroEpochDB e servidor para namespaces aninhados + validação de caminho |
| 2 | F3-F4: scoped API keys + testes de isolamento por departamento |
| 3 | F5: validação CI, smoke release |

---

Gerado por /reversa-plan em 2026-12-01