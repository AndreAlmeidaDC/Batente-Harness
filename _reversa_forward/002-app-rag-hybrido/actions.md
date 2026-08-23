# Actions: App RAG HÃ­brido (motor GraphHÃ­brido independente)

> Identificador: `002-app-rag-hybrido`
> Data: `2026-08-19`
> Roadmap: `_reversa_forward/002-app-rag-hybrido/roadmap.md`

## Resumo

| MÃ©trica | Valor |
|---------|-------|
| Total de aÃ§Ãµes | 26 |
| ParalelizÃ¡veis (`[//]`) | 8 |
| Maior cadeia de dependÃªncia | 10 |

## Fase 1, PreparaÃ§Ã£o

<!-- Setup, scaffolding, migraÃ§Ãµes iniciais, configuraÃ§Ã£o de infraestrutura local. -->

| ID | DescriÃ§Ã£o | DependÃªncias | Paralelismo | Arquivo alvo | ConfidÃªncia | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T001 | Criar app `rag` (models RagDocumento, RagChunk, RagQueryLog) e registrar em `INSTALLED_APPS` | - | - | `rag/models.py`, `settings/base.py` | ðŸŸ¢ | `[X]` |
| T002 | Adicionar dependÃªncias do motor ao `pyproject.toml` (chromadb, fastembed, neo4j, scikit-learn, tiktoken, unidecode, markitdown) | - | `[//]` | `pyproject.toml` | ðŸŸ¢ | `[X]` |
| T003 | Adicionar docker-compose do Neo4j Enterprise 5.26.9 (APOC + GDS) e variÃ¡veis de ambiente no `.env.example` | - | `[//]` | `docker-compose.yml`, `.env.example` | ðŸŸ¡ | `[X]` |
| T004 | Gerar e aplicar migraÃ§Ãµes iniciais do app `rag` | T001 | - | `rag/migrations/*.py` | ðŸŸ¢ | `[X]` |
| T005 | Criar mÃ³dulo de configuraÃ§Ã£o do motor (NEO4J_URI/USER/PASS, CHROMA_DB_PATH via settings) | T003 | `[//]` | `rag/config.py` | ðŸŸ¢ | `[X]` |

## Fase 2, Testes

<!-- Testes que precisam existir antes ou logo apÃ³s o nÃºcleo. -->

| ID | DescriÃ§Ã£o | DependÃªncias | Paralelismo | Arquivo alvo | ConfidÃªncia | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T006 | Testes dos models do app `rag` (RagDocumento, RagChunk, RagQueryLog, escopo por departamento) | T004 | `[//]` | `rag/tests/test_models.py` | ðŸŸ¢ | `[X]` |
| T007 | Teste de ingestÃ£o vetorial: leitura de PDF/planilha â†’ markdown â†’ chunks com tamanho/overlap | T002 | `[//]` | `rag/tests/test_ingestao.py` | ðŸŸ¡ | `[X]` |
| T008 | Teste de isolamento cross-department na recuperaÃ§Ã£o (vetor e grafo) | T004 | `[//]` | `rag/tests/test_isolamento.py` | ðŸŸ¢ | `[X]` |

## Fase 3, NÃºcleo

<!-- LÃ³gica central da feature. -->

| ID | DescriÃ§Ã£o | DependÃªncias | Paralelismo | Arquivo alvo | ConfidÃªncia | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T009 | IngestÃ£o: mÃ³dulo de leitura de arquivos multi-formato (PDF, CSV/XLSX, texto) para markdown | T005 | - | `rag/leitura.py` | ðŸŸ¡ | `[X]` |
| T010 | Chunking com tamanho e overlap configurÃ¡veis | T009 | - | `rag/chunks.py` | ðŸŸ¡ | `[X]` |
| T011 | Embeddings em CPU (fastembed/ONNX `intfloat/multilingual-e5-small`) com batch encode | T002 | `[//]` | `rag/embeddings.py` | ðŸŸ¢ | `[X]` |
| T012 | Base vetorial ChromaDB: coleÃ§Ã£o com metadados de tenant/department, inserÃ§Ã£o e consulta com filtro de escopo | T011, T002 | - | `rag/base_vetorial.py` | ðŸŸ¡ | `[X]` |
| T013 | Amostragem semÃ¢ntica balanceada (MiniBatchKMeans + silhouette, protÃ³tipo + diversidade) | T012 | - | `rag/amostragem.py` | ðŸŸ¡ | `[X]` |
| T014 | Schema ontolÃ³gico: extraÃ§Ã£o de tipos de entidade/relaÃ§Ã£o via LLM e persistÃªncia de `entities_types.json` no app | T013, T018 | - | `rag/schema.py`, `rag/schema/entities_types.json` | ðŸŸ¡ | `[X]` |
| T015 | ExtraÃ§Ã£o de entidades e relaÃ§Ãµes por chunk com schema estrito (via roteador de LLM) | T010, T014 | - | `rag/extracao.py` | ðŸŸ¡ | `[X]` |
| T016 | AgregaÃ§Ã£o map-reduce sem LLM (snapshot de entidades/relaÃ§Ãµes/claims) | T015 | - | `rag/agregador.py` | ðŸŸ¡ | `[X]` |
| T017 | GeraÃ§Ã£o de Cypher determinÃ­stico idempotente (MERGE) com prefixo tenant/department | T016 | - | `rag/cypher.py` | ðŸŸ¡ | `[X]` |
| T018 | ConexÃ£o Neo4j (driver Bolt) e executor de Cypher em batches/transaÃ§Ãµes | T005 | `[//]` | `rag/neo4j.py` | ðŸŸ¢ | `[X]` |
| T019 | PersistÃªncia do snapshot no Neo4j (entidades, relaÃ§Ãµes, claims) | T017, T018 | - | `rag/indexacao_grafo.py` | ðŸŸ¡ | `[X]` |
| T020 | RecuperaÃ§Ã£o vetorial top-k com escopo por departamento | T012 | - | `rag/recuperador.py` | ðŸŸ¢ | `[X]` |
| T021 | Consulta ao grafo (entidade/relaÃ§Ã£o por departamento) | T019 | - | `rag/consulta_grafo.py` | ðŸŸ¡ | `[X]` |
| T022 | GeraÃ§Ã£o: augmentation (vetor + grafo â†’ prompt pt-br/markdown) e chamada via `RoteadorLLM` do `billing_byok` | T020, T021, T005 | - | `rag/geracao.py` | ðŸŸ¡ | `[X]` |

## Fase 4, IntegraÃ§Ã£o

<!-- Cola com outras partes do sistema, contratos externos, ganchos. -->

| ID | DescriÃ§Ã£o | DependÃªncias | Paralelismo | Arquivo alvo | ConfidÃªncia | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T023 | ServiÃ§o pÃºblico `recuperar_contexto(department_id, consulta, ...)` com fallback gracioso (vetor/grafo indisponÃ­vel) e `debug_pipeline` por etapa | T022 | - | `rag/servico.py` | ðŸŸ¢ | `[X]` |
| T024 | Auditoria: gravar `RagQueryLog` a cada recuperaÃ§Ã£o e log de seguranÃ§a cross-department | T023, T006 | - | `rag/servico.py`, `rag/auditoria.py` | ðŸŸ¢ | `[X]` |

## Fase 5, Polimento

<!-- Logs, telemetria, mensagens de erro, documentaÃ§Ã£o curta. -->

| ID | DescriÃ§Ã£o | DependÃªncias | Paralelismo | Arquivo alvo | ConfidÃªncia | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T025 | `admin.py` do app `rag` para gestÃ£o de documentos e consultas | T004 | `[//]` | `rag/admin.py` | ðŸŸ¢ | `[X]` |
| T026 | Docstrings em pt-br e revisÃ£o de nomes (pt-br) em todos os mÃ³dulos do app `rag` | T023 | - | `rag/*.py` | ðŸŸ¢ | `[X]` |

## Notas de execuÃ§Ã£o

<!--
Reservado para /reversa-coding registrar avisos ou observaÃ§Ãµes que surgiram durante a execuÃ§Ã£o.
NÃ£o use isso para corrigir aÃ§Ãµes, edits manuais ficam fora desse arquivo, vÃ£o direto no cÃ³digo.
-->

## HistÃ³rico de alteraÃ§Ãµes

| Data | AlteraÃ§Ã£o | Autor |
|------|-----------|-------|
| 2026-08-19 | VersÃ£o inicial gerada por `/reversa-to-do` | reversa |
