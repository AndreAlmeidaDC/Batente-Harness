# Investigation — Feature 012: Atualização do EpochDB 1.11.2 → 1.14.2

> Selo 🟡 PLANEJADO. Artefato do agente `reversa-plan`.

**Feature:** 012-atualizacao-epochdb
**Data:** 2026-11-30
**Base:** `_reversa_forward/012-atualizacao-epochdb/requirements.md`, `_reversa_sdd/sdd/`

---

## 1. Estado atual da versão instalada

O EpochDB está instalado no venv do projeto em:
- `.venv/lib/python3.13/site-packages/epochdb/`

Versão instalada: **1.11.2** (confirmada via `pyproject.toml:49` e `uv.lock`).

### Arquivos de import direto da lib `epochdb` no projeto

| Arquivo | Linha | Import |
|---------|-------|--------|
| `rag/services/backend_epochdb.py` | 26 | `from epochdb import EpochDB` |
| `rag/services/servidor_multitenant.py` | 26-27 | `from epochdb import EpochDB` e `from epochdb.api.server import EpochDBRequestHandler` |
| `memoria_agentica/services/epoch_adapter.py` | 17 | `from epochdb import EpochDB, RemoteEpochDB` (lazy, `try/except ImportError`) |
| `rag/tests/test_contrato_epochdb_upstream.py` | 11, 22, 35 | `from epochdb import EpochDB` e `from epochdb.api.server import EpochDBRequestHandler` |

---

## 2. API pública do EpochDB 1.11.2 (versão instalada) — trechos relevantes

### `epochdb/api/server.py` — endpoints HTTP upstream

Endpoints disponíveis na 1.11.2:
```
/remember, /remember_batch, /get, /update, /delete,
/query, /multi_hop, /get_timeline, /stats, /flush, /compact, /close
```

**Não há** `/adaptive_query`, `/stream`, `/admin/reset` nem rotas de namespace/wildcard.

Parâmetros de `/query` (1.11.2):
```python
text = req_data.get("text")
k = req_data.get("k", 5)
filters = req_data.get("filters")
min_score = req_data.get("min_score", 0.0)
memories = self.db.query(text, k=k, filters=filters, min_score=min_score)
```

Parâmetros de `/multi_hop` (1.11.2):
```python
text = req_data.get("text")
hops = req_data.get("hops", 2)
k = req_data.get("k", 5)
filters = req_data.get("filters")
memories = self.db.multi_hop(text, hops=hops, k=k, filters=filters)
```

### `epochdb/api/db.py` — classe EpochDB (1.11.2)

Construtor aceita `tenant` e `namespace` como strings simples:
```python
def __init__(
    self,
    storage_dir: str = "./memory",
    ...
    tenant: Optional[str] = None,
    namespace: Optional[str] = None,
    ...
```

Métodos relevantes:
- `remember(text, triples, metadata, memory_type, atom_id) -> str`
- `remember_batch(items) -> List[str]`
- `query(text, k=5, filters=None, min_score=0.0, memory_type=None, context_window=0, expand_hops=0, cold_search_mode=None) -> List[Memory]`
- `multi_hop(text, hops=2, k=5, filters=None, context_window=0, cold_search_mode=None) -> List[Memory]`
- `entity_graph(entity_id, depth=2) -> Graph` — profundidade default 2
- `adaptive_query(query, k=5, context_window=0) -> List[Memory]` — **não existe na 1.11.2** (adicionado na 1.14.x via `AdaptiveRouter`)
- `propose(text, metadata, triples) -> Dict` — two-phase commit com validadores simbólicos

---

## 3. O que o wrapper `EpochDBMultiTenantServer` faz hoje (projeto Harness)

**Arquivo:** `rag/services/servidor_multitenant.py`

- Cada tenant recebe uma instância física isolada em `<storage_dir>/tenants/<tenant_id>/`
- Isolamento por header `X-Tenant` + allowlist (`tenant_permitido` verifica `Tenant.objects.filter(pk=..., active_plan_status=ACTIVE)`)
- Não suporta wildcard `*`/`all`
- Não suporta namespaces aninhados (`tenant/dealer-group/dealer/store`)
- Não expõe `/adaptive_query`, `/stream`, `/admin/reset`
- Reutiliza `handle_route` do upstream sem abrir socket (`_Despachante`)

---

## 4. Novidades do EpochDB 1.14.2 (do changelog upstream)

### 0.16.1 — Fix de query recall
- `is_a` / typing triples não sobrescrevem mais memórias episódicas distintas durante `/query`

### 0.16.0 — Precisão-first retrieval
- Pool amplo de candidatos + rerank de precisão; `top_k` pequeno após busca ampla
- Decomposição de query
- Cold-tier BM25
- `COORDINATOR_QUERY_TIMEOUT` / `COORDINATOR_GRAPH_TIMEOUT` default 12s
- `MAX_QUERY_K` default 50 (limita `k` no cliente)

### 0.15.0 — Hierarchical Multi-Level Scoping
- Namespaces aninhados arbitrários (`tenant/dealer-group/dealer/store`)
- Wildcard `group_WELLER/*` com scoped API keys e `HTTP 403` para partições não autorizadas
- `SHARD_EMBED_QUEUE_LIMIT` 8 → 100.000
- ThreadPoolExecutor dedicado (`max_workers=max(128, cpu_count * 16)`)
- SSE non-blocking (`put_nowait` com evição)
- Gunicorn backlog 32768
- 25.000 conexões máximas, 5.000 keep-alive
- `remember_batch` vetorizado com caller-supplied atom ID preservation
- SQLite WAL + busy timeout 60s + retry exponencial

### 0.14.1 — GLiNER zero-shot + process-level model pooling
- `gliner>=0.2.0` para extração de entidades/relacionamentos
- Cache compartilhado de embedder/extractor entre partições (elimina ~600MB duplicado por tenant)

### 0.14.0 — Unified "All Namespaces" wildcard
- `*` / `all` em `/entity_graph`, `/stats`, `/export`, `/skills`, `/entity_types`
- Agrega partições dentro de um tenant preservando isolamento entre tenants

### 0.13.2 — Modelos próprios + replicas/sharding
- `jersobh/epochdb-embed-0.6b` (1024-dim) e `jersobh/epochdb-extractor-0.8B`
- `docker-compose.replicas.yml`, `docker-compose.sharded-ha.yml`
- Fix de entity graph traversal depth (remove clamping artificial 2/4 hops; permite 1–10)

### 0.9.0 — Replica set com consistência
- Write Consistency Levels (ONE/QUORUM/ALL)
- Read Repair para leitura
- `/admin/reset` cluster-wide

---

## 5. Mudanças esperadas nos 4 arquivos de import direto

| Arquivo | Mudança esperada | Prioridade |
|---------|-----------------|------------|
| `backend_epochdb.py` | Construtor `EpochDB()` pode ter novos parâmetros; `query()` aceita `cold_search_mode`, `expand_hops`, `context_window`; `remember_batch` com caller-supplied atom ID | Alta |
| `servidor_multitenant.py` | Manter isolamento por diretório físico; avaliar se precisa de ajuste para nomespaces aninhados (feature futura) | Média |
| `cliente_epochdb.py` | Timeout pode precisar respeitar `COORDINATOR_QUERY_TIMEOUT` (12s); avaliar novos endpoints se usados | Média |
| `test_contrato_epochdb_upstream.py` | Atualizar para refletir nova API pública | Alta |

---

## 6. Formato de armazenamento em disco (tiered storage)

O EpochDB organiza persistência em **hot tier** (RAM + WAL) e **cold tier** (Parquet). Entre 11.x e 1.14.x, estruturas de ficheiros, índices ou metadados podem não ser retrocompatíveis.

**Arquivos a verificar:**
- `epochdb/storage/hot_tier.py`
- `epochdb/storage/cold_tier.py`
- `epochdb/storage/skill_index.py`
- `docs/guide/tiered-storage.md` (no repo upstream)

**Ação:** Fazer snapshot do `epochdb_data` antes do upgrade; testar abertura em ambiente isolado com dados reais.

---

## 7. Isolamento multi-tenant e LGPD (impacto na Política de IA)

### Isolamento atual (mantido na 012)
- Diretório físico por tenant: `<storage_dir>/tenants/<tenant_id>/`
- Header `X-Tenant` + allowlist de banco de dados
- Sem wildcard, sem namespaces aninhados

### Impacto na Política de IA (avaliação para features 013/014/015)

| Recurso futuro | Impacto na Política de IA | Ação |
|----------------|--------------------------|------|
| Wildcard `*`/`all` (contexto pleno) | Se agente acessa todos os namespaces do tenant, dados sensíveis podem ser lidos por outros departamentos | Revisar seção LGPD (`dados_sensiveis_externo_permitido`, `anonimizacao_obrigatoria`) e conformidade (nível de risco PL 2338) |
| Namespaces aninhados (isolamento por depto) | Sub-namespaces precisam de validação de que não cruzam fronteira do tenant | Não exige mudança na Política de IA, mas `EpochDBMultiTenantServer` precisa validar rigorosamente |
| Adaptive Query | Estratégia de busca escolhida pelo EpochDB; não expõe dados além do acesso do agente | Sem impacto direto na Política de IA |

### Conclusão para a 012
A feature 012 **não altera o modelo PoliticaIA nem os guardrails** em `agente_runtime/grafo/politica_guardrails.py`. O EpochDB é infraestrutura de memória, não provedor LLM/tool/MCP/A2A. A Política de IA continua com fail-closed: sem política ativa, nada externo é liberado.

---

## 8. Testes dependentes (~26 arquivos)

### `rag/tests/`
- `test_contrato_epochdb_upstream.py` — contrato mínimo da API pública
- `test_backend_epochdb.py` — repositório RAG sobre EpochDB real
- `test_fachada_vetorial_epochdb.py` — fachada vetorial: indexação, busca, isolamento
- `test_recuperador_epochdb.py` — orquestrador de recuperação por namespace
- `test_grafo_epochdb.py` — consulta de grafo via `multi_hop`/KG
- `test_servidor_multitenant.py` — servidor multi-tenant: X-Tenant, allowlist, rotas
- `test_cliente_epochdb.py` — cliente remoto: X-Tenant, erros, retry
- `test_comando_epochdb_server.py` — comando `epochdb_server`
- `test_purge_tenant.py` — rota `POST /purge_tenant`
- `test_isolamento_tenant.py` — isolamento de embeddings entre PMEs
- `test_matriz_isolamento_epochdb.py` — matriz de isolamento
- `test_auditoria_rag.py` — auditoria de recuperação
- `test_avaliacao_epochdb.py` — avaliação offline
- `test_e2e_embed_local.py` / `test_e2e_embed_gemini.py` — E2E de embed
- `test_dimensao_modelo.py` — guarda de dimensão
- `test_camadas.py` — camadas sobre fachada
- `test_escopo_epochdb.py` — fontes e namespaces
- `test_embedder_remoto.py` — contrato HTTP do embedder remoto

### `memoria_agentica/tests/`
- `test_epoch_adapter.py` — adaptador EpochDB
- `test_governanca_retencao.py` — purge com EpochDB
- `test_isolamento.py` — namespace distingue departamentos
- `test_pendencias_fechamento.py` — usa `epochdb_id`

### Modo de execução
Todos rodam em **modo embarcado** (`EPOCHDB_URL` vazio, `tmp_path`), sem serviço externo.

---

## 9. Riscos e mitigações

| Risco | Probabilidade | Impacto | Mitigação |
|-------|---------------|---------|-----------|
| Breaking changes na API pública (11.x → 1.14.x) | Alta | Alto | Revisar `CHANGELOG.md`, `docs/api/`, `tests/test_api_v1.py` antes de tocar nos 4 arquivos de import direto |
| Incompatibilidade de formato de disco (hot/cold tier) | Média | Alto | Snapshot do `epochdb_data` antes do upgrade; testar abertura em ambiente isolado |
| Conflito de dependências transitórias no `uv.lock` | Média | Médio | `uv lock --check` e revisão manual de `hnswlib`, `httpx`, `gliner`, etc. |
| Novo `MAX_QUERY_K=50` limita buscas existentes | Baixa | Médio | Verificar se alguma consulta do Harness pede `k > 50` |
| Vazamento de dados entre tenants (wildcard futuro) | Baixa (não nesta feature) | Crítico | Não implementar wildcard nesta feature; manter isolamento por diretório físico |

---

## 10. Interfaces afetadas

| Interface | Arquivo | Mudança |
|-----------|---------|---------|
| Contrato HTTP EpochDB | `_reversa_forward/009-epochdb-banco-unico-rag/interfaces/epochdb-http.md` | Revisar se rotas `/adaptive_query`, `/stream` precisam ser adicionadas |
| Embed internal | `_reversa_forward/009-epochdb-banco-unico-rag/interfaces/embed-internal.md` | Sem mudança (embedder remoto B2 continua) |

---

Gerado por /reversa-plan em 2026-11-30