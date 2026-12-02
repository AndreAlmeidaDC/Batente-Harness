# Data Delta — 009-epochdb-banco-unico-rag

> Feature: `009-epochdb-banco-unico-rag`
> Data: `2026-10-07` (revisão de escopo e governança)
> Base: modelo atual em `rag/models.py` + settings em `harness_base_pme/settings/base.py`
> Nota: o `_reversa_sdd/` não extrai o modelo do app `rag/` (lacuna da extração — apenas `domain.md` D005 cita isolamento do app); este delta é o diff conceitual sobre o **código legado real**.

## 1. Control plane (Django/Postgres) — o que muda

### 1.1 Campos removidos

| Tabela | Campo | Motivo | Fase |
|--------|-------|--------|------|
| `rag_tenantragconfig` | `neo4j_habilitado` | Neo4j sai (Fase 3) — grafo vira KG do EpochDB, sem flag própria | T032 |
| `rag_tenantragconfig` | `neo4j_uri` | idem | T032 |
| `rag_tenantragconfig` | `neo4j_username` | idem | T032 |
| `rag_tenantragconfig` | `neo4j_password` | idem (nunca logar — padrão de segredos) | T032 |

### 1.2 Tabelas removidas

| Tabela | Motivo | Fase |
|--------|--------|------|
| `rag_embeddings` (coluna `vector` do pgvector) | Vetores vivem no EpochDB; control plane não guarda vetor | T050 (migration `SeparateDatabaseAndState` + `DropModel`) |

### 1.3 Campos alterados

| Tabela | Antes | Depois | Motivo | Fase |
|--------|-------|--------|--------|------|
| `rag_ragchunk` | `chroma_id` (unique) | `vetor_id` (unique) | O ID externo deixa de ser do Chroma e passa a ser o `memory_id` do EpochDB; rename evita mentira semântica | T040 |

### 1.4 Campos mantidos (sem mudança)

| Campo | Por quê |
|-------|---------|
| `TenantRagConfig.modelo_embeddings` | Permanece após revisão para resolver o modelo local padrão ou Gemini quando autorizado pela política corporativa; persistir tarefa, dimensão e fingerprint do índice |
| `TenantRagConfig.embedding_api_key` | **Não manter segredo em texto no modelo**: substituir por referência de segredo no vault ou credencial de plataforma; política do tenant/company controla Gemini; app resolve o segredo apenas depois de autorização |
| Configuração de modelo | Persistir provedor/modelo, tarefa (embedding/extração), dimensão/fingerprint e versão; nenhuma configuração de tenant/agente pode contornar política corporativa |
| Escopo de acesso por agente | Persistir flags explícitas agente/departamento/empresa; empresa false por padrão; validar que departamentos pertencem ao mesmo tenant |
| `TenantRagConfig.chunk_*` (modo/overlap/tamanho) | Regra de chunking é control plane, independente do store |
| `RagDocumento` (todo) | Control plane: fonte de verdade p/ reindexação (D-04) |
| `RagChunk.content/escopo/source_reference` | Texto do chunk permanece em Postgres — é o que a UI exibe e o que reindexa |
| `RagQueryLog` | Observabilidade de consultas, sem dependência de store |

### 1.5 Settings (não são tabelas, mas são "modelo de config")

| Setting | Antes | Depois |
|---------|-------|--------|
| `RAG_BACKEND_VETORIAL` | `chroma`/`pgvector` | **removido** (FASE 5) — backend único |
| **`RAG_BACKEND`** (transitória) | — | **novo**: `chroma` (default) \| `epochdb` — flag de rollback das FASEs 2→5 (D-09/M06); some na FASE 5 |
| `CHROMA_DB_PATH` | `data/chroma_db` | **removido** |
| `NEO4J_URI/USERNAME/PASSWORD/TIMEOUT` | `neo4j://localhost:7687` etc. | **removidos** |
| `EPOCHDB_URL` | — | **novo**: `http://epochdb:8642` (rede interna); **vazia = modo embarcado** (dev/teste single-process) — D5/D-07 |
| `EPOCHDB_STORAGE_DIR` | — | **novo**: `data/epochdb/` (embarcado) / volume do serviço (remoto) |
| `EPOCHDB_TIMEOUT` | — | **novo**: timeout do cliente remoto (default 10s) |
| `EPOCHDB_TOKEN` | — | **novo** (opcional): token entre cliente e wrapper — evolução de auth |
| `RAG_EMBED_URL` | — | **novo**: `http://app:8000` — destino do `RemoteEmbedder` (B2, M04) |
| `RAG_EMBED_TOKEN` | — | **novo** (opcional): token do `POST /internal/embed` |
| `EPOCHDB_TENANTS_ALLOWLIST` (implícito) | — | **novo**: allowlist derivada de `Tenant` ativo via ORM no processo `manage.py epochdb_server` (RN-06) — não é env por tenant |

`.env.example` refletir tudo (o teste `test_toda_variavel_lida_pelos_settings_existe_no_env_example` — atualmente **vermelho na suíte**, corrigir junto).

## 2. Data plane (EpochDB) — estado fora do Django

- **Localização**: volume Docker `epochdb_data` → `storage_dir/tenants/<tenant_id>/` (isolamento físico, D-03).
- **Conteúdo por tenant**: vetores, chunks indexados, KG de triplas e memória recuperável. Metadados obrigatórios incluem `tenant_id`, tipo de escopo e IDs de origem; memória privada inclui `agent_template_id` e `session_id`. Fontes compartilhadas usam escopos department/company separados.
- **Dimensão/modelo**: persistir fingerprint com provedor, modelo, tarefa, dimensão e versão; bloquear query com configuração incompatível e publicar índice versionado/reindexar antes da troca.
- **Purge LGPD**: RF-09 — rota **`POST /purge_tenant` do wrapper** (M07): para a instância → remove `storage_dir/tenants/<id>/` → dropa do registry; `limpar_retidos()` usa essa rota (o app nunca opera arquivos do serviço).
- **Embeddings e grafo**: `auto_extract=False` fixo; embeddings são calculados pelo app via B2. Extração de triplas é etapa separada no app (local padrão, Gemini somente com política autorizadora), validada e enviada em `metadata.triples` com origem/confiança/versão. EpochDB não recebe credenciais nem egress.
- **Política e credenciais**: a decisão efetiva exige capacidade habilitada na plataforma e opt-in da empresa/tenant; agente só pode escolher uma opção permitida. Negação é default e precede qualquer envio; credenciais ficam no vault/app, nunca em campo de texto, env ou logs do EpochDB.
- **Retenção**: `observabilidade/compliance.py` ganha o braço EpochDB em `limpar_retidos(tenant_id, ...)` (7 → 8 superfícies).

## 3. Migrações Django necessárias

| # | Migration | Fase | Conteúdo |
|---|-----------|------|----------|
| M1 | `rag/0008_rename_chroma_id_vetor_id` | T040 | rename field (state-only seguro) |
| M2 | `rag/0009_remove_tenantragconfig_neo4j_*` | T032 | remove 4 campos |
| M3 | `rag/0010_drop_rag_embeddings` | T050 | `SeparateDatabaseAndState` + `DeleteModel` (drop table) |

Ordem: M2 (Fase 3) → M1 (Fase 4) → M3 (Fase 5) — cada uma com `makemigrations --check` + `migrate` verdes em CI.

## 4. Migração de dado entre stores

**n/a** — corte limpo (D-04): nada migra. Prova de retorno: `RagDocumento` PENDING → pipeline de indexação recria vetores/KG em `tenants/<id>`. Dados atuais (chroma/pgvector/neo4j) são descartáveis (requirements §9/D3).
