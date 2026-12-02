# Ações — Feature 012: Atualização do EpochDB 1.11.2 → 1.14.2

> Selo 🟡 PLANEJADO. Artefato do agente `reversa-to-do`.

**Feature:** 012-atualizacao-epochdb
**Data:** 2026-11-30
**Base:** `_reversa_forward/012-atualizacao-epochdb/roadmap.md`, `_reversa_forward/012-atualizacao-epochdb/investigation.md`

---

## Resumo

- Total de ações: 34
- Total de ações paralelizáveis (`[//]`): 12
- Maior cadeia de dependência: T001 → T003 → T005 → T007 → T009 → T011 → T013 → T015 → T017 → T019 → T021 → T023 → T025 → T027 → T029 → T031 → T033 (17 ações sequenciais)

---

## Fase 1 — Preparação (setup, configuração, lockfile)

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confiança | Status |
|----|-----------|--------------|-------------|--------------|-----------|--------|
| T001 | Atualizar `pyproject.toml`: `epochdb==1.11.2` → `epochdb==1.14.2` | — | `[//]` | `pyproject.toml` | 🟢 | [X] |
| T002 | Re-run `uv lock` e verificar `uv lock --check` limpo | T001 | — | `uv.lock` | 🟡 | [X] |
| T003 | Revisar dependências transitórias do EpochDB 1.14.2 (hnswlib, httpx, gliner, etc.) para conflitos no `uv.lock` | T001 | `[//]` | `uv.lock` | 🟡 | [X] |

---

## Fase 2 — Testes (contrato upstream antes do núcleo)

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confiança | Status |
|----|-----------|--------------|-------------|--------------|-----------|--------|
| T004 | Revisar `CHANGELOG.md` e `docs/api/` do EpochDB 1.14.2 para identificar breaking changes na API pública | T001 | `[//]` | `_reversa_forward/012-atualizacao-epochdb/investigation.md` | 🟡 | [X] |
| T005 | Atualizar `test_contrato_epochdb_upstream.py` para refletir a nova API pública (imports, `remember_batch`, `EpochDBRequestHandler`) | T004 | — | `rag/tests/test_contrato_epochdb_upstream.py` | 🟡 | [X] |
| T006 | Adicionar testes para novos endpoints (`/adaptive_query`, `/stream`) se aplicáveis ao wrapper Harness | T005 | `[//]` | `rag/tests/test_contrato_epochdb_upstream.py` | 🔴 | [X] |

---

## Fase 3 — Núcleo (4 arquivos de import direto + cliente + servidor)

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confiança | Status |
|----|-----------|--------------|-------------|--------------|-----------|--------|
| T007 | Ajustar `backend_epochdb.py` para novos parâmetros de `query()` (`cold_search_mode`, `expand_hops`, `context_window`) e `remember_batch` com caller-supplied atom ID | T005 | — | `rag/services/backend_epochdb.py` | 🟡 | [X] |
| T008 | Ajustar `fachada_vetorial_epochdb.py` para respeitar `MAX_QUERY_K=50` e adicionar suporte opcional a cold-tier BM25 | T007 | `[//]` | `rag/services/fachada_vetorial_epochdb.py` | 🟡 | [X] |
| T009 | Ajustar `recuperador_epochdb.py` para decomposição de query e limite `MAX_QUERY_K` no total de resultados | T008 | `[//]` | `rag/services/recuperador_epochdb.py` | 🟡 | [X] |
| T010 | Ajustar `grafo_epochdb.py` para `entity_graph` com profundidade 1–10 hops e BFS distance pruning | T009 | `[//]` | `rag/services/grafo_epochdb.py` | 🟢 | [X] |
| T011 | Ajustar `cliente_epochdb.py` para timeout respeitar `COORDINATOR_QUERY_TIMEOUT` (12s) e validar `/query`, `/multi_hop`, `/delete`, `/remember` com X-Tenant + allowlist | T005 | — | `rag/services/cliente_epochdb.py` | 🟢 | [X] |
| T012 | Validar `servidor_multitenant.py` com isolamento por diretório físico por tenant (sem wildcard, sem namespaces aninhados nesta feature) | T011 | `[//]` | `rag/services/servidor_multitenant.py` | 🟢 | [X] |
| T013 | Ajustar `epoch_adapter.py` (memória CoALA) para API 1.14.2: `remember`, `search`, `propose`, `supersede`, `timeline`, `entity_graph` | T007 | — | `memoria_agentica/services/epoch_adapter.py` | 🟡 | [X] |

---

## Fase 4 — Integração (configuração, infraestrutura, contratos)

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confiança | Status |
|----|-----------|--------------|-------------|--------------|-----------|--------|
| T014 | Atualizar `.env.example` e `.env.producao` com novas variáveis do EpochDB 1.14.2 (`COORDINATOR_QUERY_TIMEOUT`, `COORDINATOR_GRAPH_TIMEOUT`, `MAX_QUERY_K`, `SHARD_EMBED_QUEUE_LIMIT`) | T002 | `[//]` | `.env.example`, `.env.producao` | 🟢 | [X] |
| T015 | Verificar `Dockerfile` para instalação de novas dependências transitórias do EpochDB 1.14.2 | T003 | `[//]` | `Dockerfile` | 🟢 | [X] |
| T016 | Validar `docker-compose.yml`: serviço `epochdb` na mesma imagem, porta 8001 interna, rede `backend`, volume `epochdb_data` | T015 | `[//]` | `docker-compose.yml` | 🟢 | [X] |
| T017 | Atualizar `scripts/smoke_release.sh` para validar EpochDB no release (build → migrate → health → estáticos → chat autenticado) | T016 | `[//]` | `scripts/smoke_release.sh` | 🟢 | [X] |
| T018 | Fazer snapshot/cópia de segurança do diretório `epochdb_data` antes do upgrade e testar abertura em ambiente isolado | T003 | `[//]` | `data/epochdb` (snapshot) | 🟡 | [X] |
| T019 | Verificar se alguma consulta do Harness pede `k > 50` (novo `MAX_QUERY_K` default) e ajustar se necessário | T009 | `[//]` | `rag/services/` | 🟢 | [X] |

---

## Fase 5 — Polimento (testes dependentes, CI, validação de isolamento/LGPD)

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confiança | Status |
|----|-----------|--------------|-------------|--------------|-----------|--------|
| T020 | Atualizar testes de backend: `test_backend_epochdb.py`, `test_fachada_vetorial_epochdb.py`, `test_recuperador_epochdb.py`, `test_grafo_epochdb.py` | T007, T008, T009, T010 | `[//]` | `rag/tests/` | 🟡 | [X] |
| T021 | Atualizar testes de servidor e cliente: `test_servidor_multitenant.py`, `test_cliente_epochdb.py`, `test_purge_tenant.py`, `test_comando_epochdb_server.py` | T011, T012 | `[//]` | `rag/tests/` | 🟡 | [X] |
| T022 | Atualizar testes de memória CoALA: `test_epoch_adapter.py`, `test_governanca_retencao.py`, `test_isolamento.py`, `test_pendencias_fechamento.py` | T013 | `[//]` | `memoria_agentica/tests/` | 🟡 | [X] |
| T023 | Atualizar testes de isolamento e matriz: `test_isolamento_tenant.py`, `test_matriz_isolamento_epochdb.py`, `test_isolamento.py` | T012 | `[//]` | `rag/tests/`, `memoria_agentica/tests/` | 🟢 | [X] |
| T024 | Atualizar testes de auditoria e avaliação: `test_auditoria_rag.py`, `test_avaliacao_epochdb.py` | T009 | `[//]` | `rag/tests/` | 🟢 | [X] |
| T025 | Validar `makemigrations --check` limpo (sem novas migrations geradas pelo upgrade) | T013 | `[//]` | — | 🟢 | [X] |
| T026 | Rodar `ruff check .` e `ruff format --check` limpos | T025 | `[//]` | — | 🟢 | [X] |
| T027 | Rodar suíte completa de testes (`pytest -q`) do escopo: 100% verde em modo embarcado | T020, T021, T022, T023, T024 | — | — | 🟢 | [ ] |
| T028 | Validar serviço `epochdb` no docker-compose sobe e passa no healthcheck (`curl -f http://localhost:8001/health`) | T016 | `[//]` | — | 🟢 | [X] |
| T029 | Validar observabilidade/compliance.py: purge best-effort no EpochDB (LGPD) continua funcionando | T022 | `[//]` | `observabilidade/compliance.py` | 🟢 | [ ] |
| T030 | Validar que Política de IA do tenant continua fail-closed (sem alteração nos guardrails) | T025 | `[//]` | `agente_runtime/grafo/politica_guardrails.py` | 🟢 | [X] |
| T031 | Rodar smoke de release completo: build → migrate → health → estáticos → chat autenticado | T017, T028 | — | `scripts/smoke_release.sh` | 🟢 | [ ] |

---

## Observações

- T006 (novos endpoints `/adaptive_query`, `/stream`) está marcado 🔴 porque depende de decisão futura se o wrapper Harness vai expor essas rotas. Pode ser removido ou adiado para feature 015.
- T018 (snapshot de `epochdb_data`) é crítica antes de qualquer alteração nos arquivos de import direto.
- T027 é o gate final: todos os ~26 testes devem passar em modo embarcado (`EPOCHDB_URL` vazio, `tmp_path`).
- A Política de IA não é alterada nesta feature (conforme roadmap seção 3).

---

Gerado por /reversa-to-do em 2026-11-30