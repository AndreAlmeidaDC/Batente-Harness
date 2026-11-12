# Interface — EpochDB HTTP (serviço interno) — rotas REAIS do upstream

> Feature: `009-epochdb-banco-unico-rag`
> Tipo: HTTP (rede interna `backend`, sem porta publicada no host)
> Cliente: `rag/services/cliente_epochdb.py` (`RemoteEpochDB` + header `X-Tenant`) · seletor de modo: `rag/services/backend_epochdb.py` (`criar_backend_epochdb`)
> Servidor: `rag/services/servidor_multitenant.py` (`EpochDBMultiTenantServer`) — executado via `python manage.py epochdb_server` (mesma imagem do app, D-07)
> Upstream verificado em: `/tmp/epochdb/epochdb/api/server.py` (`handle_route`, HEAD `b20debe`) · pin de versão: `epochdb==1.11.2` (fix de `cold_tier._row_to_atom`; regressão `test_repositorio_recupera_dados_apos_reabertura`)
> ⚠️ **Corrigido em 2026-10-03 (M02)**: a versão anterior citava `/forget` e parâmetro `vector`, que **não existem** no upstream.

## 1. Request (upstream de fábrica)

Todas as rotas são **POST**, JSON; o upstream **não tem auth nem multi-tenant** — ambos são acrescentados pelo wrapper:

| Elemento | Requisito |
|----------|-----------|
| Header `X-Tenant` | **Obrigatório (wrapper):** validado contra allowlist via ORM (`multi_tenant.Tenant` ativo). Ausente/inválido → `403 {"erro": "tenant_desconhecido"}` |
| Contexto de agente/sessão | Obrigatório para memória privada: agente e sessão são validados contra o tenant no control plane; contexto não é confiado como filtro livre do cliente |
| `Content-Type` | `application/json` |

### Rotas do upstream (payload real)

| Rota | Body | Uso no harness |
|------|------|----------------|
| `POST /remember` | `{"text", "metadata"?}` → `{"atom_id"}` | Indexação unitária (remanescente; preferir batch) |
| `POST /remember_batch` | `{"items": [{text, metadata}...]}` → `{"atom_ids"}` | **Ingestão (M11)** — indexação de doc multi-chunk em 1 chamada |
| `POST /query` | `{"text", "k"=5, "filters"?, "min_score"=0.0}` → `{"memories": [...]}` | Recuperação vetorial via embedder injetado; wrapper aplica tenant/agente/sessão e permissões de fonte |
| `POST /multi_hop` | `{"text", "hops"=2, "k"=5, "filters"?}` → `{"memories": [...]}` | Retrieval de grafo; wrapper aplica o mesmo escopo e autorização (substitui `rag/consulta_grafo.py`) |
| `POST /delete` | `{"memory_id", "hard"=false}` → `{"status": "ok"}` | Purge unitária (soft/hard) — **não existe `/forget`** |
| `POST /get` | `{"memory_id"}` → átomo ou `{"memory": null}` | Inspeção/debug |
| `POST /update` | `{"memory_id", "text", "metadata"?}` → `{"status": "ok"}` | Correção de chunk |
| `POST /get_timeline` | `{"entity_id"?, "start"?, "end"?}` → `{"memories": [...]}` | Enumeração (workaround de purge por ausência de `/list`) |
| `POST /stats` | `{}` → estatísticas | Healthcheck do serviço (compose) + smoke release — **por tenant** (exige `X-Tenant` + allowlist) |
| `POST /flush` / `/compact` / `/close` | `{}` → `{"status": "ok"}` | Manutenção: flush WAL, compactação, shutdown gracioso (parar serviço) |

> **Sem parâmetro `vector`:** o upstream é *text-in* — `engine.remember()/query()` embutem no servidor via embedder injetado (ver §3).
> O wrapper **não reimplementa rota nenhuma**: despacha para `EpochDBRequestHandler.handle_route` (`_Despachante`), preservando 404 `Unknown route` e 400 do upstream. `POST /close` esquece a instância do registry (o próprio upstream já fecha o banco; o wrapper **não** chama `db.close()` de novo).

### Rotas acrescentadas pelo wrapper (não são do upstream)

| Rota | Body | Semântica |
|------|------|-----------|
| `POST /purge_tenant` (M07) | `{"tenant": "<id>", "hard": true}` | Para a instância do tenant → remove `storage_dir/tenants/<id>/` → dropa do registry → `{"status": "purga_ok"}`. `hard` **default `true`**; `hard=false` é modo soft: só fecha/esquece a instância **sem** apagar dados. Nunca operar arquivos por fora do processo. |
| `GET /health` | — | `200 {"status": "ok"}` sem exigir `X-Tenant` (alavancagem/monitoramento); qualquer outro método/caminho `GET` → `405` |

Regras do purge: corpo sem `tenant` → `400 {"erro": "tenant_invalido"}`; header `X-Tenant` presente e divergente do body → `403`; tenant fora da allowlist → `403`. Idempotente.

## 2. Response

| Cenário | Status | Body |
|---------|--------|------|
| Sucesso | `200` | JSON da rota (ex.: `{"memories": [...]}`) |
| Tenant fora da allowlist | `403` | `{"erro": "tenant_desconhecido"}` |
| Corpo inválido | `400` | `{"erro": "<detalhe>"}` |
| Método errado (`GET` fora de `/health`, ou não-POST) | `405` | `{"erro": "metodo_invalido"}` |
| Rota inexistente | `404` | `{"error": "Unknown route: ..."}` |
| Instância do tenant em criação/transição | `503` | `{"erro": "instancia_indisponivel"}` — cliente tenta retry |
| Exceção não mapeada do upstream | `500` | `{"erro": "falha_interna"}` (log com traceback; nunca derruba o serviço) |

## 3. Embeddings — caminho B2 (embedder proxy) — M04/M05

O upstream exige embedder (`engine.py:_get_embedder` **lança** `ValueError` se `model=None`) e **não aceita vetor pré-computado**. Em vez de rodar modelo/llave dentro do serviço:

1. `epochdb_server` cria a instância do tenant e **injeta** o embedder: `instancia._embedder = criar_embedder_remoto(...)` (`EmbedderRemoto`, **padrão do serviço** — monta `RAG_EMBED_URL` + `/internal/embed/`, `fingerprint_indice` e token do tenant) ou `EmbedderDireto(...)` (modo embarcado) — antes de qualquer encode (`auto_extract=False`, `wal_use_uring=False`).
2. `RemoteEmbedder.encode(text)` → `POST /internal/embed {tenant, textos, consulta}` no **app** (contrato em `interfaces/embed-internal.md`).
3. O app resolve modelo/fingerprint e política efetiva: local por padrão; Gemini apenas se plataforma e empresa/tenant autorizarem. Credencial vem do vault/app; **EpochDB não tem chave nem egress**.
4. `auto_extract=False` fixo: extração de triplas é separada do embedding e roda no app em `rag/extrator_grafo.py` (`ExtratorGrafo`): resolve provedor/modelo pelo roteador do tenant, decide a política corporativa **antes** de qualquer LLM (Ollama = local; Gemini = externo, nega sem rede), valida as relações (schema, sem auto-relação, confiança em `[0,1]`, dedup pela maior confiança) e devolve `TriplaValidada` com `documento_id`, `chunk_id`, `confianca`, `extrator` (versão do modelo) e `provedor` — as triplas vão em `metadata.triples` e a proveniência em `TriplaValidada.metadados` (RN-10).
5. Mudança de modelo ou dimensão não mistura índices: fingerprint incompatível falha explicitamente e exige reindexação versionada.

## 4. Erros do cliente (semântica para o harness)

| Erro de rede/HTTP | Exceção mapeada | Ação |
|-------------------|-----------------|------|
| Conexão recusada/timeout | `ServidorIndisponivel` | Retry 3x backoff 1s/2s/4s **só** 503/timeout (transitórios) |
| `403` | `TenantDesconhecido` | **Sem** retry — falha alto (nunca silenciar vazamento) |
| `400` | `ValidacaoEpochDB` | Sem retry; log com detalhe, sem corpo completo |

## 5. Idempotência

- `/remember`/`/remember_batch`: upsert por conteúdo/`atom_id` — reindexar `RagDocumento` PENDING é seguro.
- `/delete` com `hard=true`: idempotente (2ª chamada = no-op).
- `/purge_tenant`: idempotente (instância inexistente = sucesso).
- `/query`, `/multi_hop`, `/stats`: sem efeito colateral.

## 6. Timeouts

| Camada | Valor |
|--------|-------|
| Cliente → wrapper | 10s default (`EPOCHDB_TIMEOUT`); `/multi_hop` com hops ≥ 3 → 30s |
| Wrapper → instância | lock só para **criação/purge** (leitura usa `_internal_lock` do EpochDB); criação/load ≤ 5s (flag `--timeout-criacao`) antes de `503` — a criação **segue em background** e a próxima chamada a encontra pronta |
| `EmbedderRemoto` → app `/internal/embed` | 30s (lote de embeddings pode demorar no 1º encode); 1 retry |
| Retry geral | 3 tentativas, backoff 1s/2s/4s, só 503/timeout |

## 7. Segurança

- Serviço **sem** porta publicada (rede `backend` `internal: true` — invariante CI `test_compose_portas.py`).
- Sem egress no EpochDB: embeddings locais e chamadas Gemini governadas são mediadas pelo app; invariante de rede **intacta**.
- Credenciais somente no vault/app; nunca em model fields de texto, env do serviço, log, trace ou request desta interface.
- Filtros de tenant/agente/sessão são impostos no servidor; empresa é deny-by-default e só se habilita por configuração explícita do agente.
- `X-Tenant` validado por allowlist (ORM) antes de rotear; token opcional `EPOCHDB_TOKEN` = evolução documentada.
