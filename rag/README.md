# rag

> Motor de recuperacao e geracao sobre o EpochDB (banco único: vetor + triplas de grafo) + LLM. Feature 009 concluída: ChromaDB, pgvector e Neo4j foram removidos. Melhorias: chunking otimizado (1200 chars/20% overlap), re-ranking MMR, fontes rastreadas com documento/página/seção, carregamento lazy do modelo (não bloqueia boot).

**Conecta com:** agente_runtime (sessions), contexto (pipeline), multi_tenant (isolamento)

**Segurança e governança (LGPD):**
- Retenção: 90 dias (completa) / 180 dias (total) / eliminação após 180 dias
- Anonimização após 90 dias (prompt → "[DADOS PESSOAIS REMOVIDOS]", employee → hash)
- `LOG_CONTEUDO_CONVERSA=False` em produção (texto da conversa não vai para log)
- Isolamento por tenant/namespace no EpochDB
- Pré-carregamento do modelo é lazy (não bloqueia o boot do Django)
- Fontes rastreadas: documento, página, seção, trecho_inicio/fim, score

---

## Primeiro usuário / super admin

O super admin é o primeiro usuário com acesso total ao ambiente e habilita o RAG híbrido (vetor + grafo) sobre EpochDB.

```bash
# dev / local
uv run python manage.py migrate
uv run python manage.py createsuperuser

# modo full / produção (Docker)
docker compose up -d postgres
docker compose run --rm migrate
docker compose run --rm app python manage.py createsuperuser
docker compose up -d app celery celery-beat
```

> **Versão 1 — Divulgação (tudo completo):** em produção (`DEBUG=False`) use `DJANGO_SECRET_KEY` real, PostgreSQL, `ALLOWED_HOSTS` sem curingas e `VAULT_MODE=hashicorp`. O super admin acessa `/admin/` e `/super-admin/`.

## Primeira execução: download do modelo de embeddings

Na primeira indexação ou consulta, o `fastembed` baixa o modelo
`intfloat/multilingual-e5-large` (**~2,2 GB**) e a chamada só termina depois
do download. Não é travamento: as execuções seguintes usam o cache.

- Precisa de rede (HuggingFace / Google Storage) e espaço em disco.
- O cache padrão é `<tmp>/fastembed_cache`, perdido no reboot; para
  persistir, defina `FASTEMBED_CACHE_PATH` (e um volume, no Docker).
- Sem rede, o boot não quebra (carregamento lazy), mas a primeira
  indexação falha — use um modelo de API no `TenantRagConfig`.

Detalhes operacionais em [`docs/rag/README.md`](../docs/rag/README.md) (§3).

## Visao Geral

```
┌─────────────────────────────────────────────────────────┐
│                  RAG sobre EpochDB                       │
├─────────────────────────────────────────────────────────┤
│                                                          │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  │
│  │  EpochDB     │  │  EpochDB     │  │   LLM        │  │
│  │  (vetorial)  │  │  (triplas)   │  │  (geracao)   │  │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘  │
│         │                  │                  │          │
│         └──────────────────┼──────────────────┘          │
│                            │                              │
│                    ┌───────▼───────┐                      │
│                    │  Recuperador  │                      │
│                    │  (camadas)    │                      │
│                    └───────────────┘                      │
└─────────────────────────────────────────────────────────┘
```

Serviço `epochdb` (mesma imagem do app, rede `backend` interna, sem
egress): wrapper multi-tenant (`X-Tenant` → instância física por tenant)
em `rag/services/servidor_multitenant.py`. Embeddings pelo app via
`POST /internal/embed/` (modelo local padrão; Gemini só com política
corporativa). Modo embarcado (`EPOCHDB_URL` vazia) só em dev/teste
single-process.

---

## Modelos

### RagDocumento

Documento fonte submetido para indexacao.

| Campo | Tipo | Descricao |
|-------|------|-----------|
| `escopo` | Choice | empresa / departamento / agente |
| `tenant` | FK -> Tenant | Tenant |
| `department` | FK -> Department | Departamento (nullable) |
| `agent_template` | FK -> AgentTemplate | Agente (nullable) |
| `document_name` | CharField | Nome do documento |
| `status` | Choice | PENDING / INDEXED / FAILED |
| `mime_type` | CharField | Tipo MIME |
| `chunk_total` | PositiveInt | Total de chunks |

### RagChunk

Chunk do documento com referencia ao indice EpochDB.

| Campo | Tipo | Descricao |
|-------|------|-----------|
| `document` | FK -> RagDocumento | Documento pai |
| `escopo` | Choice | empresa / departamento / agente |
| `chunk_index` | PositiveInt | Indice do chunk |
| `content` | TextField | Conteudo do chunk |
| `vetor_id` | CharField | ID do chunk no EpochDB (renomeado de `chroma_id` na feature 009) |
| `source_reference` | CharField | Referencia da fonte |

### RagQueryLog

Auditoria de queries de recuperacao.

| Campo | Tipo | Descricao |
|-------|------|-----------|
| `department` | FK -> Department | Departamento |
| `query` | TextField | Query original |
| `modo` | Choice | hibrido / vetor / grafo |
| `results_count` | PositiveInt | Numero de resultados |
| `duration_ms` | PositiveInt | Duracao |

---

## 3 Escopos de Indexacao

| Escopo | Visibilidade |
|--------|-------------|
| `empresa` | Todos os departamentos do tenant |
| `departamento` | Apenas o departamento |
| `agente` | Apenas o agente especifico |

Memória privada é isolada por tenant/agente/sessão; departamento e
empresa são opt-in por agente (empresa negada por padrão). Namespaces:
`empresa`, `departamento:<id>`, `agente:<id>`.

---

## Pipeline de Recuperacao

```
Query do usuario
        │
        ▼
┌───────────────┐
│  Embedding    │  via POST /internal/embed/ (app; política governa Gemini)
└───────┬───────┘
        │
        ▼
┌───────────────┐     ┌───────────────┐
│  EpochDB      │     │  EpochDB      │
│  (query)      │     │  (multi_hop)  │
└───────┬───────┘     └───────┬───────┘
        │                      │
        └──────────┬───────────┘
                   ▼
          ┌────────────────┐
          │  União de      │
          │  camadas       │
          └────────┬───────┘
                   ▼
          ┌────────────────┐
          │  Resposta LLM  │
          │  (contexto)    │
          └────────────────┘
```

Avaliação offline em `rag/services/avaliacao.py` com corpus versionado
(`rag/tests/fixtures/corpus_avaliacao_v1.json`): Recall@k, MRR, nDCG,
precisão de fontes, p95 e paridade entre backends.

---

## Conexao com o Harness

| App | Dependencia |
|-----|------------|
| agente_runtime | Session -> RagQueryLog |
| contexto | Pipeline de contexto inclui RAG |
| multi_tenant | Tenant/Department -> RagDocumento |
| interface_no_code | Upload de documentos no wizard |

---

## Testes

```powershell
uv run python -m pytest rag/tests/ -v
```

Embebido em `tmp_path` com embedder falso (sem rede, sem modelo, sem
Postgres vetorial). Purge LGPD por tenant: `POST /purge_tenant`
(ver seção 1.2 de `docs/operacao.md`).
