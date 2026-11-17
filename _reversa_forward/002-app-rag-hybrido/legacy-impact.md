# Impacto no Legado — 002-app-rag-hybrido

> Feature: `002-app-rag-hybrido`
> Data: `2026-11-14`
> Estado da política de edição do legado no momento da execução: `allowLegacyEdits: true`, `allowedPaths: []` (projeto inteiro liberado)

## Tabela de arquivos afetados

| Arquivo afetado | Componente | Tipo | Severidade | Justificativa |
|-----------------|------------|------|------------|---------------|
| `rag/models.py` | `RagDocumento`, `RagChunk`, `RagQueryLog` | componente-novo | HIGH | Models do app RAG criados (Fase 0, T001) |
| `rag/migrations/*.py` | Migrações iniciais RAG | delta-de-dados | HIGH | Migrações iniciais do app `rag` (T004) |
| `rag/config.py` | Config do motor RAG | delta-de-contrato-externo | MEDIUM | `NEO4J_URI/USER/PASS`, `CHROMA_DB_PATH` via settings (T005) |
| `rag/leitura.py` | Leitura multi-formato | componente-novo | MEDIUM | Leitura de PDF/CSV/XLSX/texto para markdown (T009) |
| `rag/chunks.py` | Chunking | componente-novo | MEDIUM | Chunking com tamanho e overlap configuráveis (T010) |
| `rag/embeddings.py` | Embeddings CPU | componente-novo | MEDIUM | fastembed/ONNX com batch encode (T011) |
| `rag/base_vetorial.py` | Base vetorial ChromaDB | componente-extinto | HIGH | Coleção ChromaDB com metadados tenant/department (T012, removido pela feature 009) |
| `rag/amostragem.py` | Amostragem semântica | componente-novo | BAIXO | MiniBatchKMeans + silhouette (T013) |
| `rag/schema.py` | Schema ontológico | componente-novo | MEDIUM | Extração de tipos de entidade/relação via LLM (T014) |
| `rag/extracao.py` | Extração de entidades/relações | componente-novo | MEDIUM | Extração por chunk com schema estrito (T015) |
| `rag/agregador.py` | Agregação map-reduce | componente-novo | MEDIUM | Snapshot de entidades/relações/claims (T016) |
| `rag/cypher.py` | Geração Cypher | componente-extinto | HIGH | Cypher determinístico idempotente MERGE (T017, removido pela feature 009) |
| `rag/neo4j.py` | Conexão Neo4j | componente-extinto | HIGH | Driver Bolt e executor Cypher (T018, removido pela feature 009) |
| `rag/indexacao_grafo.py` | Indexação grafo | componente-extinto | HIGH | Persistência snapshot no Neo4j (T019, removido pela feature 009) |
| `rag/recuperador.py` | Recuperação vetorial | componente-novo | MEDIUM | Top-k com escopo por departamento (T020) |
| `rag/consulta_grafo.py` | Consulta grafo | componente-extinto | HIGH | Entidade/relação por departamento (T021, removido pela feature 009) |
| `rag/geracao.py` | Geração aumentada | componente-novo | MEDIUM | Augmentation vetor+grafo → prompt pt-br (T022) |
| `rag/servico.py` | Serviço público | componente-novo | MEDIUM | `recuperar_contexto()` com fallback gracioso (T023) |
| `rag/auditoria.py` | Auditoria RAG | componente-novo | BAIXO | Grava `RagQueryLog` e log de segurança (T024) |
| `rag/admin.py` | Admin Django | delta-de-contrato-externo | BAIXO | Admin para gestão de documentos e consultas (T025) |

## Diff conceitual por componente

### Armazenamento vetorial
**Antes (feature 002):** ChromaDB como base vetorial com coleções por tenant/department, inserção e consulta com filtro de escopo.
**Depois (pós-feature 009):** ChromaDB removido por completo. Vetores vivem no EpochDB via fachada `BaseVetorial` sobre `criar_backend_epochdb`.

### Grafo de conhecimento
**Antes (feature 002):** Neo4j com driver Bolt, Cypher determinístico idempotente (MERGE), persistência de snapshots de entidades/relações/claims.
**Depois (pós-feature 009):** Neo4j removido por completo. Grafo vive no EpochDB como KG de triplas via `multi_hop`, com extração separada do app (`TriplaValidada`, `ExtratorGrafo`).

### Configurações
**Antes (feature 002):** `NEO4J_URI/USER/PASS`, `CHROMA_DB_PATH` em settings.
**Depois (pós-feature 009):** Removidos. Substituídos por `EPOCHDB_URL`, `EPOCHDB_STORAGE_DIR`, `EPOCHDB_TIMEOUT`, `EPOCHDB_TOKEN`, `RAG_EMBED_URL`, `RAG_EMBED_TOKEN`.

## Preservadas

As seguintes decisões da feature 002 continuam válidas após a migração para EpochDB:
- Modelos `RagDocumento`, `RagChunk`, `RagQueryLog` (control plane, fonte de verdade para reindexação)
- Recuperação com isolamento por department/tenant
- Geração aumentada (RAG) via `RoteadorLLM`
- Auditoria via `RagQueryLog`
- Admin Django para gestão de documentos

## Modificadas

As seguintes decisões da feature 002 foram substituídas pela feature 009:
- Base vetorial ChromaDB → EpochDB
- Grafo Neo4j → EpochDB KG de triplas
- Configurações `NEO4J_*`/`CHROMA_DB_PATH` → `EPOCHDB_*`/`RAG_EMBED_*`
- Módulos `base_vetorial.py` (chroma), `cypher.py`, `neo4j.py`, `consulta_grafo.py`, `indexacao_grafo.py` removidos
