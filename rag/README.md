# rag

> Motor GraphHibrido de recuperacao e geracao: ChromaDB (vetorial) + Neo4j (grafo) + LLM.

**Conecta com:** agente_runtime (sessions), contexto (pipeline), multi_tenant (isolamento)

---

## Visao Geral

```
┌─────────────────────────────────────────────────────────┐
│                  RAG GraphHibrido                        │
├─────────────────────────────────────────────────────────┤
│                                                          │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  │
│  │  ChromaDB    │  │   Neo4j      │  │   LLM        │  │
│  │  (vetorial)  │  │  (grafo)     │  │  (geracao)   │  │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘  │
│         │                  │                  │          │
│         └──────────────────┼──────────────────┘          │
│                            │                              │
│                    ┌───────▼───────┐                      │
│                    │  HybridRetriever│                    │
│                    │  (combinacao)  │                    │
│                    └───────────────┘                      │
└─────────────────────────────────────────────────────────┘
```

---

## Modelos

### RagDocumento

Documento fonte submetido para indexacao hibrida.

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

Chunk do documento com referencia ao indice vetorial.

| Campo | Tipo | Descricao |
|-------|------|-----------|
| `document` | FK -> RagDocumento | Documento pai |
| `escopo` | Choice | empresa / departamento / agente |
| `chunk_index` | PositiveInt | Indice do chunk |
| `content` | TextField | Conteudo do chunk |
| `chroma_id` | CharField | ID unico no ChromaDB |
| `source_reference` | CharField | Referencia da fonte |

### RagQueryLog

Auditoria de queries de recuperacao hibrida.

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

---

## Pipeline de Recuperacao

```
Query do usuario
        │
        ▼
┌───────────────┐
│  Embedding    │  fastembed ONNX (paraphrase-multilingual)
└───────┬───────┘
        │
        ▼
┌───────────────┐     ┌───────────────┐
│  ChromaDB     │     │   Neo4j       │
│  (similarity) │     │  (cypher)     │
└───────┬───────┘     └───────┬───────┘
        │                      │
        └──────────┬───────────┘
                   ▼
          ┌────────────────┐
          │  Reranking     │
          │  + Combinacao  │
          └────────┬───────┘
                   ▼
          ┌────────────────┐
          │  Resposta LLM  │
          │  (contexto)    │
          └────────────────┘
```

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
