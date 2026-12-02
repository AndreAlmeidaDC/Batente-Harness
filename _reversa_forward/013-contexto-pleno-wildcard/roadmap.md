# Roadmap — Feature 013: Contexto Pleno (wildcard `*`/`all`) no EpochDB

> Selo 🟡 PLANEJADO. Artefato do agente `reversa-plan`.

**Feature:** 013-contexto-pleno-wildcard
**Data:** 2026-12-01
**Base:** `_reversa_forward/013-contexto-pleno-wildcard/requirements.md`, `_reversa_sdd/prd.md`, `_reversa_sdd/sdd/`

---

## 1. Visão geral

Estender o `EpochDBMultiTenantServer` para suportar wildcard `*`/`all` em consultas agregadas dentro de um tenant, permitindo que agentes com permissão de "contexto pleno" acessem todo o contexto de um cliente/demanda, sem quebrar o isolamento entre tenants.

A feature depende da feature 012 (EpochDB 1.14.2 já instalada). O EpochDB 1.14.2 suporta wildcard nativamente; o wrapper Harness precisa ser estendido para expor esse recurso com validação rigorosa de isolamento.

---

## 2. Fases de implementação

| Fase | Objetivo | Artefatos | Critério de saída |
|------|----------|-----------|-------------------|
| **F1** | Estender `servidor_multitenant.py` para wildcard `*`/`all` | `rag/services/servidor_multitenant.py` | Consulta com `*` retorna dados de todos os namespaces do tenant |
| **F2** | Adicionar validação de isolamento por tenant no wildcard | `servidor_multitenant.py`, `cliente_epochdb.py` | Consulta com `*` de tenant A não retorna dados de tenant B (403) |
| **F3** | Adicionar mecanismo de autorização por agente para contexto pleno | `servidor_multitenant.py`, views de agente | Agentes sem permissão recebem 403 ao tentar wildcard |
| **F4** | Atualizar testes de isolamento e servidor | `rag/tests/test_servidor_multitenant.py`, `test_isolamento_tenant.py`, `test_cliente_epochdb.py` | 100% dos testes verdes em modo embarcado |
| **F5** | Atualizar configuração e infraestrutura | `.env.example`, `.env.producao`, `scripts/smoke_release.sh` | Smoke release passa com wildcard |
| **F6** | Validar CI e Política de IA | `ruff check`, `pytest`, `makemigrations --check` | CI verde; Política de IA não alterada |

---

## 3. Impacto na Política de IA (avaliação prévia)

### O que NÃO muda nesta feature
- Não são adicionados campos ao modelo `PoliticaIA`
- Não são alterados os guardrails em `agente_runtime/grafo/politica_guardrails.py`
- O `PoliticaIAGateMiddleware` continua exigindo política publicada

### O que precisa ser avaliado contra a Política de IA

| Recurso | Impacto potencial | Ação necessária |
|---------|-------------------|-----------------|
| **Wildcard `*`/`all`** (contexto pleno) | Se um agente acessa todos os namespaces do tenant, dados sensíveis de um departamento podem ser lidos por outro | Revisar seção LGPD (`dados_sensiveis_externo_permitido`, `anonimizacao_obrigatoria`) e seção conformidade (nível de risco PL 2338) |
| **Autorização por agente** | Quem pode usar o wildcard é decisão de negócio (papel/permissão no tenant) | Não exige mudança na Política de IA, mas a configuração de papel deve respeitar o princípio de menor privilégio |

---

## 4. Riscos e mitigações

| Risco | Probabilidade | Impacto | Mitigação |
|-------|---------------|---------|-----------|
| Vazamento de dados entre tenants via wildcard | Baixa | Crítico | Validação rigorosa de allowlist por tenant antes de qualquer consulta com `*` |
| Agente não autorizado acessando contexto pleno | Média | Alto | Verificação de permissão no nível da aplicação antes de expor o wildcard |
| Consulta agregada muito grande impactando performance | Média | Médio | Respeitar `MAX_QUERY_K=50` (herdado da feature 012) |

---

## 5. Dependências externas

- **EpochDB 1.14.2** (instalado na feature 012) — suporte nativo a wildcard `*`/`all`
- **Dependências transitórias**: já resolvidas na feature 012
- **Docker**: serviço `epochdb` na mesma imagem do app (feature 012)
- **CI/CD**: GitHub Actions com `uv sync --frozen`, `ruff check`, `pytest`, `makemigrations --check`

---

## 6. Critérios de aceitação (DoD)

- [ ] `EpochDBMultiTenantServer` aceita `namespace=*` ou `namespace=all`
- [ ] Wildcard respeita isolamento por tenant (403 para cross-tenant)
- [ ] Apenas agentes autorizados usam o wildcard (403 para não autorizados)
- [ ] Testes de isolamento passam (100% verde)
- [ ] `makemigrations --check` limpo
- [ ] `ruff check .` e `ruff format --check` limpos
- [ ] Política de IA do tenant continua funcionando (fail-closed sem alteração)

---

## 7. Cronograma sugerido

| Semana | Atividade |
|--------|-----------|
| 1 | F1-F2: estender servidor multi-tenant para wildcard + validação de isolamento |
| 2 | F3-F4: autorização por agente + testes de isolamento |
| 3 | F5-F6: configuração, infraestrutura, CI verde, smoke release |

---

Gerado por /reversa-plan em 2026-12-01