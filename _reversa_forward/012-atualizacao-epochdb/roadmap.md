# Roadmap — Feature 012: Atualização do EpochDB 1.11.2 → 1.14.2

> Selo 🟡 PLANEJADO. Artefato do agente `reversa-plan`.

**Feature:** 012-atualizacao-epochdb
**Data:** 2026-11-30
**Base:** `_reversa_forward/012-atualizacao-epochdb/requirements.md`, `_reversa_sdd/prd.md`, `_reversa_sdd/sdd/`

---

## 1. Visão geral

Atualizar o EpochDB da versão 1.11.2 (pin exato) para 1.14.2, mantendo o isolamento multi-tenant atual (diretório físico por tenant via `EpochDBMultiTenantServer`), sem quebrar o RAG híbrido, a memória agêntica CoALA, o purge LGPD e a integração com o serviço `epochdb` no docker-compose.

A Política de IA do tenant (fail-closed) **não é alterada** por esta feature — o EpochDB é infraestrutura de memória, não provedor LLM/tool/MCP/A2A. No entanto, o upgrade habilita futuras features de governança de memória (wildcard `*`, namespaces aninhados, adaptive query) que precisarão ser avaliadas contra a seção LGPD/conformidade da Política de IA quando implementadas.

---

## 2. Fases de implementação

| Fase | Objetivo | Artefatos | Critério de saída |
|------|----------|-----------|-------------------|
| **F1** | Atualizar versão e lockfile | `pyproject.toml`, `uv.lock` | `uv lock --check` limpo; `epochdb==1.14.2` resolvido |
| **F2** | Ajustar 4 arquivos de import direto da lib | `rag/services/backend_epochdb.py`, `servidor_multitenant.py`, `memoria_agentica/services/epoch_adapter.py`, `rag/tests/test_contrato_epochdb_upstream.py` | Testes de contrato passam com API 1.14.2 |
| **F3** | Ajustar cliente remoto e serviço multi-tenant | `rag/services/cliente_epochdb.py`, `servidor_multitenant.py` | `/query`, `/multi_hop`, `/delete`, `/remember` funcionam com X-Tenant + allowlist |
| **F4** | Ajustar fachada vetorial, recuperador, grafo | `fachada_vetorial_epochdb.py`, `recuperador_epochdb.py`, `grafo_epochdb.py` | Busca top-k, multi_hop, entity_graph funcionam com novos parâmetros (MAX_QUERY_K, cold-tier BM25, depth 1-10) |
| **F5** | Ajustar adaptador de memória CoALA | `memoria_agentica/services/epoch_adapter.py` | `remember`, `search`, `propose`, `supersede`, `timeline`, `entity_graph` mapeados para API 1.14.2 |
| **F6** | Atualizar testes dependentes (~26 arquivos) | `rag/tests/`, `memoria_agentica/tests/` | 100% dos testes verdes em modo embarcado |
| **F7** | Atualizar configuração e infraestrutura | `.env.example`, `.env.producao`, `docker-compose.yml`, `Dockerfile`, `scripts/smoke_release.sh` | Smoke release passa (build → migrate → health → estáticos → chat autenticado) |
| **F8** | Validar isolamento, LGPD e CI | Testes de isolamento, `observabilidade/compliance.py`, gates de CI | Sem regressão de isolamento tenant/namespace; `makemigrations --check` limpo; `ruff` limpo |

---

## 3. Impacto na Política de IA (avaliação prévia)

### O que NÃO muda nesta feature
- Não são adicionados campos ao modelo `PoliticaIA`
- Não são alterados os guardrails em `agente_runtime/grafo/politica_guardrails.py`
- O `PoliticaIAGateMiddleware` continua exigindo política publicada antes de liberar a interface
- O EpochDB não entra nas seções de provedores, tools, MCP, A2A, plugins ou skills da Política

### O que precisa ser avaliado quando as features 013/014/015 forem implementadas

| Recurso futuro | Impacto potencial na Política de IA | Ação necessária |
|----------------|-------------------------------------|-----------------|
| **Wildcard `*`/`all`** (contexto pleno) | Se um agente acessa todos os namespaces do tenant, dados sensíveis de um departamento podem ser lidos por outro | Revisar seção LGPD (`dados_sensiveis_externo_permitido`, `anonimizacao_obrigatoria`) e seção conformidade (nível de risco PL 2338) |
| **Namespaces aninhados** (isolamento por depto) | Isolamento físico já existe por tenant; sub-namespaces precisam de validação de que não cruzam fronteira do tenant | Não exige mudança na Política de IA, mas o `EpochDBMultiTenantServer` precisa validar rigorosamente |
| **Adaptive Query** | Estratégia de busca escolhida pelo EpochDB; não expõe dados além do que o agente já tem acesso | Sem impacto direto na Política de IA |

---

## 4. Riscos e mitigações

| Risco | Probabilidade | Impacto | Mitigação |
|-------|---------------|---------|-----------|
| Breaking changes na API pública (11.x → 1.14.x) | Alta | Alto | Revisar `CHANGELOG.md`, `docs/api/`, `tests/test_api_v1.py` antes de tocar nos 4 arquivos de import direto |
| Incompatibilidade de formato de disco (hot/cold tier) | Média | Alto | Snapshot do `epochdb_data` antes do upgrade; testar abertura em ambiente isolado com dados reais |
| Vazamento de dados entre tenants (wildcard futuro) | Baixa (não nesta feature) | Crítico | Não implementar wildcard nesta feature; manter isolamento por diretório físico por tenant |
| Conflito de dependências transitórias no `uv.lock` | Média | Médio | `uv lock --check` e revisão manual de `hnswlib`, `httpx`, `gliner`, etc. |
| Novo `MAX_QUERY_K=50` limita buscas existentes | Baixa | Médio | Verificar se alguma consulta do Harness pede `k > 50`; ajustar se necessário |

---

## 5. Dependências externas

- **EpochDB upstream:** v1.14.2 no PyPI (release 18/11/2026)
- **Dependências transitórias:** `hnswlib`, `httpx`, `intervaltree`, `numpy`, `pint`, `pyarrow`, `requests`, `rtree`, `sortedcontainers`, `z3-solver`, `zstandard` (+ `gliner>=0.2.0` se usar zero-shot extraction)
- **Docker:** serviço `epochdb` na mesma imagem do app, porta 8001 interna, rede `backend` sem porta publicada
- **CI/CD:** GitHub Actions com `uv sync --frozen`, `ruff check`, `pytest`, `makemigrations --check`

---

## 6. Critérios de aceitação (DoD)

- [ ] `pyproject.toml` e `uv.lock` refletem `epochdb==1.14.2`
- [ ] `uv lock --check` passa
- [ ] `makemigrations --check` limpo (sem novas migrations)
- [ ] `ruff check .` e `ruff format --check` limpos
- [ ] Todos os ~26 testes em `rag/tests/` e `memoria_agentica/tests/` passam em modo embarcado (`EPOCHDB_URL` vazio, `tmp_path`)
- [ ] Serviço `epochdb` no docker-compose sobe e passa no healthcheck (`curl -f http://localhost:8001/health`)
- [ ] Smoke de release (`scripts/smoke_release.sh`) passa: build → migrate → health → estáticos → chat autenticado
- [ ] Sem regressão de isolamento por tenant/namespace no RAG e na memória agêntica
- [ ] Política de IA do tenant continua funcionando (fail-closed sem alteração nos guardrails)

---

## 7. Cronograma sugerido

| Semana | Atividade |
|--------|-----------|
| 1 | F1-F2: versão, lockfile, 4 arquivos de import direto, contrato de teste |
| 2 | F3-F5: cliente remoto, servidor multi-tenant, fachada, recuperador, grafo, adaptador CoALA |
| 3 | F6: atualização dos ~26 testes dependentes |
| 4 | F7-F8: configuração, infraestrutura, validação de isolamento/LGPD, CI verde, smoke release |

---

Gerado por /reversa-plan em 2026-11-30