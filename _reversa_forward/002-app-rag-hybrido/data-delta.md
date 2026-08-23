# Data Delta: App RAG Híbrido

> Identificador: `002-app-rag-hybrido`
> Data: `2026-08-19`
> Requirements: `_reversa_forward/002-app-rag-hybrido/requirements.md`
> Confidência: 🟢 CONFIRMADO, 🟡 INFERIDO, 🔴 LACUNA

## Visão geral

O app `rag` é um componente novo e não modifica modelos existentes do Harness. Ele introduz:

1. **Models Django próprios** (novos, em `rag/models.py`), escopados por `Department` (FK de `multi_tenant`), para controle de ingestão e auditoria.
2. **Base vetorial ChromaDB** (fora do PostgreSQL): coleção persistente com metadados de `tenant_id`/`department_id` por chunk.
3. **Grafo Neo4j** (fora do PostgreSQL): nós de entidade com `tenant_id`/`department_id`, relações com `strength`/`count`/`description`, e metadados de origem.

## Models novos (app `rag`)

### RagDocumento

Rastreia o arquivo-fonte submetido para indexação.

```
RagDocumento {
  id: UUID (PK, default uuid4)
  department: FK(Department, PROTECT, related_name="rag_documentos")
  document_name: CharField(255)
  status: CharField(20)          // PENDING | INDEXED | FAILED
  mime_type: CharField(50, blank)
  chunk_total: PositiveInteger(default 0)
  erro: TextField(blank)
  created_at: DateTimeField(auto_now_add)
}
```

- Migração: nova tabela `rag_ragdocumento`.
- Índice: `department`.

### RagChunk

Espelha os chunks na base vetorial, mantendo referência ao documento e escopo por departamento (também usado para auditoria e re-indexação).

```
RagChunk {
  id: UUID (PK, default uuid4)
  document: FK(RagDocumento, CASCADE, related_name="rag_chunks")
  department: FK(Department, PROTECT, related_name="rag_chunks")
  chunk_index: PositiveInteger
  content: TextField
  chroma_id: CharField(64, unique)          // id no ChromaDB (uuid)
  source_reference: CharField(255, blank)   // página/seção
  created_at: DateTimeField(auto_now_add)
}
```

- Migração: nova tabela `rag_ragchunk`.
- Índices: `department`, `chroma_id` (unique).

### RagQueryLog

Auditoria das consultas de recuperação híbrida (espelha a necessidade de rastreabilidade do Harness).

```
RagQueryLog {
  id: BigAutoField (PK)
  department: FK(Department, PROTECT, related_name="rag_queries")
  query: TextField
  modo: CharField(20)               // hibrido | vetor | grafo
  results_count: PositiveInteger(default 0)
  duration_ms: PositiveInteger(default 0)
  origem: CharField(255, blank)     // contexto pipeline / runtime / debug
  created_at: DateTimeField(auto_now_add)
}
```

- Migração: nova tabela `rag_ragquerylog`.
- Índice: `department`, `created_at`.

## Schema ontológico (`entities_types.json`)

Arquivo versionado dentro do app (ex.: `rag/schema/entities_types.json`), com estrutura:

```json
{
  "tipos_entidade": { "TIPO": { "contagem": N, "descricao": "..." } },
  "tipos_relacionamento": { "RELACAO": { "contagem": N, "descricao": "..." } }
}
```

- **Premissa:** global com prefixo de `tenant_id`/`department_id` nos nós do Neo4j (cada entidade carrega `tenantId` e `departmentId`); filtro obrigatório em toda consulta Cypher.

## Base vetorial ChromaDB

- Banco persistente local (ex.: `data/chroma_db` fora do repositório, ou configurável via settings).
- Coleção única `rag_documentos` com metadados por chunk: `{ "department_id": ..., "tenant_id": ..., "source": ..., "chunk_id": ... }`.
- **Escopo por departamento:** filtro de metadados na query (nunca retornar chunk de outro departamento).

## Grafo Neo4j

- Nós de entidade com labels do schema (`PESSOA`, `CONCEITO`, ...) e propriedades:
  - `id` (string estável), `name`, `description`, `freq`, `tenantId`, `departmentId`, `chunkIds`.
- Relações com `strength`, `count`, `description`, `chunkIds`.
- **MERGE idempotente:** re-indexação não duplica (depende de `id` estável por tenant+department+nome).
- Escopo: toda consulta filtra por `tenantId`/`departmentId`.

## Migrações necessárias

| Tipo | Objeto | Observação |
|------|--------|-----------|
| Nova | `rag_ragdocumento` | app `rag` |
| Nova | `rag_ragchunk` | app `rag` |
| Nova | `rag_ragquerylog` | app `rag` |

Nenhuma tabela existente é alterada (componente independente).

## Rollback

- Remover app `rag` de `INSTALLED_APPS` e dropar as tabelas `rag_*`.
- Dados em ChromaDB/Neo4j são externos; manter `debug_pipeline` e testes para validação antes de mudanças destrutivas.

---
Gerado por reversa-plan em 2026-08-19
Sessão: 002-app-rag-hybrido