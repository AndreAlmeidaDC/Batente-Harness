# Investigation — EpochDB como banco único do RAG

> Feature: `009-epochdb-banco-unico-rag`
> Data: `2026-10-03`
> Fonte primária: código-fonte clonado em `/tmp/epochdb` (HEAD `b20debe`, 2026-10-02)

## 1. Pesquisa de fundo

### Estado atual do legado (3 stores)

| Store | Papel | Código | Problema |
|-------|-------|--------|----------|
| Chroma | vetores | `rag/base_vetorial.py`, `data/chroma_db/` | dependência pesada (opentelemetry, onnxruntime), arquivo local, sem ACID |
| pgvector | vetores (opt-in) | `rag/base_vetorial_pgvector.py` | 2º banco só p/ vetores; coluna `vector` em `rag_embeddings` |
| Neo4j | grafo | `rag/neo4j.py`, `rag/cypher.py`, `rag/consulta_grafo.py`, `rag/indexacao_grafo.py` | 3º serviço no build; queries Cypher espalhadas |

Gêmeos de fachada quase-idênticos (vetor chroma ≈ vetor pgvector) + retrieval híbrido orquestrando três backends — clássica violação de "um serviço por conceito" (§2 `docs/standards/python.md`).

### EpochDB

- **Fonte**: https://github.com/jersobh/epochdb (MIT, clone `/tmp/epochdb`)
- Motor único: HNSW (RAM) + Parquet (disco frio) + WAL ACID + KG por triplas + memória de longo prazo; exposto por `ThreadingEpochDBServer` (stdlib `http.server`, POST-only).
- **Rotas reais verificadas** (M02, `epochdb/api/server.py:50-121`): `/remember`, `/remember_batch`, `/get`, `/update`, `/delete`, `/query`, `/multi_hop`, `/get_timeline`, `/stats`, `/flush`, `/compact`, `/close`. **Não existem** `/forget` nem `/reset`, nem parâmetro `vector` (API é *text-in*).
- Benchmarks do README são self-reportados — trate como 🟡 até reproduzir.

## 2. Fatos verificados no código-fonte

| # | Fato | Arquivo | Impacto na feature |
|---|------|---------|--------------------|
| F1 | Servidor serve **UM** `db` (single-tenant, sem auth) | `epochdb/api/server.py` | Exige wrapper multi-tenant (D-05) |
| F2 | ~~chave no `__init__`~~ **corrigido (M12):** `OPENAI_API_KEY` é lida **lazy no primeiro encode** (`OpenAIEmbedder._init_config`) — sob **B2 o env do serviço não recebe chave alguma**; embedder é injetado | `epochdb/engine.py` (`_get_embedder`, `OpenAIEmbedder`) | B2/M04: custódia de chave permanece no vault/app |
| F3 | **Sem** delete-por-filtro e **sem** rota `/list`; delete unitário = `/delete {memory_id, hard}` | `epochdb/api/server.py:76-80` | Purge por tenant = rota do wrapper `/purge_tenant` (M07) em vez de app mexer em arquivos |
| F4 | `dim` default **384**; `model=None` → `_get_embedder()` **lança `ValueError`** ("No embedding model configured") — zero-vectors ocorrem só em caminhos internos de estado | `epochdb/engine.py` (`_get_embedder`) | `dim=1024` + embedder **injetado obrigatoriamente** antes do 1º encode (B2) |
| F5 | `delete(memory_id, hard)` suporta soft/hard | `epochdb/api/server.py:76-80` | Soft-delete + GC é opção de purge unitária |
| F6 | Filtros estilo Mongo | `epochdb/api/db.py` | Filtro lógico `tenant_id` aplicável em queries (camada D-03) |
| F7 | `tenant` dado ao `EpochDB(..., tenant=<id>)` → partição física `storage_dir/tenants/<id>` | `epochdb/engine.py:76-78` | Isolamento físico por tenant (D-03) |
| F8 | Deps core: `numpy`, `pyarrow`, `hnswlib`, `z3-solver`, `intervaltree`, `pint`; `sentence-transformers` só no extra `[embeddings]` | `pyproject.toml:20-41` | Sob B2 o extra **não** é necessário (app embute); wheels cp314 = spike M01/T000 |
| F9 | `get_timeline()` sem `entity_id` retorna todas as memórias | `epochdb/api/server.py:98-102` | Enumeração de apoio à purga (complementa M07) |
| F10 | Existe **`/remember_batch {items: [...]}`** (lote nativo) | `epochdb/api/server.py:57-60` | Ingestão de doc multi-chunk em 1 chamada (M11) |
| F11 | `auto_extract=True` usa `_fact_extractor` com `extraction_model`/`EPOCHDB_EXTRACTION_MODEL`/`GEMINI_MODEL` (chave LLM no serviço) | `epochdb/engine.py:72,999` | Fixar `auto_extract=False`; triplas vêm do app via `metadata.triples` (M05) |
| F12 | Compose: `backend` = `internal: true` (sem egress); egress **só** app/celery/beat (`docker-compose.yml:255-263`) | `docker-compose.yml` | B2 preserva a invariante: epochdb sem egress, sem segredo |
| F13 | Rotas são **text-in**: `engine.remember()/query()` embutem no servidor; **não existe** aceitar vetor pré-computado pela API | `epochdb/engine.py:729+`, `api/server.py` | Base do B2: injetar `RemoteEmbedder`/`EmbedderDireto` em vez de fuçar internals |

## 3. Alternativas avaliadas

| Alternativa | Porquê foi descartada |
|-------------|------------------------|
| **A. Manter os 3 stores** (status quo) | Duplicação de fachada, 3 serviços no build, dívida já mapeada; não resolve acoplamento |
| **B. Trocar só o grafo (Neo4j → Kuzu/NetworkX) e manter chroma+pgvector** | Continua 2 backends de vetor gêmeos; redes de dependência idênticas |
| **C. Qdrant (vetor) + Kuzu (grafo)** | 2 services + 2 protocólos — mesmo problema estrutural, sem KG/memória unificados |
| **D. pgvector único + grafo em tabela relacional** | Funciona p/ vetor, mas reintroduz Cypher→SQL custom; sem WAL/consistência de grafo |
| **E. EpochDB único com wrapper multi-tenant (ESCOLHIDO)** | 1 serviço, 1 protocolo, vetor+grafo+memória no mesmo motor; MIT; Python; comportamento verificado no fonte |

### Embeddings (decisão B2, 2026-10-03)

| Opção | Porquê foi descartada / escolhida |
|-------|-----------------------------------|
| **B1 — servidor embute de verdade** (rotas de fábrica + chave/egress no serviço) | Quebra a invariante "só app/worker/beat têm egress" (F12) e tira a chave BYOK do vault; teste de rede do CI quebraria |
| **A — vetores pré-computados no cliente** | API upstream não aceita vetor (F13) → exigiria internals do engine = acoplamento alto a projeto jovem |
| **B2 — embedder proxy (ESCOLHIDO)** | `RemoteEmbedder` injetado chama `POST /internal/embed` do app; chave no vault, egress só no app, reusa `rag/embeddings.py` atuais; ~50 linhas |

## 4. Padrões aplicáveis

| Padrão | Onde aplicar |
|--------|--------------|
| Fachada única + Protocol (§5 python.md) | `rag/contracts.py` + `rag/services/backend_epochdb.py` |
| Registry + lock p/ criação de instância (§3 python.md) | `EpochDBMultiTenantServer` — registry `tenant→instância` com `threading.Lock` |
| DI leve (§2 python.md) | `BackendRAG` injetado no pipeline de recuperação |
| Retry só transitório 503/429/500 (skill `llm-patterns`) | Cliente remoto: `ServidorIndisponivel` com backoff |
| Teste de vazamento como falha | `rag/tests/test_isolamento.py` já existe — manter verde com EpochDB |
| Ratchet de lint | Nenhum código novo acima da baseline (`scripts/lint-baseline.txt` = 553) |

## 5. Links

- https://github.com/jersobh/epochdb — fonte (clonado `/tmp/epochdb`)
- `epochdb/api/server.py` (rotas reais), `epochdb/api/db.py` (fachada `EpochDB`), `epochdb/engine.py` (`_get_embedder`, `remember`, partição de tenant L76-78) — arquivos de contrato
- `docker-compose.yml:255-263` — invariantes de rede (F12)
- `requirements.md` §9 (D1–D4) + `melhorias.md` (M01–M13) — decisões do usuário
