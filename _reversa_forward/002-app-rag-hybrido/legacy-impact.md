# Legacy Impact: App RAG Híbrido

> Identificador: `002-app-rag-hybrido`
> Data: `2026-08-19`

> **Cenário greenfield, sem legado pré-existente.** Âncora: `prd.md` + specs SDD.
> Todos os arquivos criados mapeiam-se a componentes das specs em `_reversa_sdd/sdd/`.
> Tipo de impacto aplicado: `componente-novo` para tudo. As seções "Preservadas"
> e "Modificadas" ficam vazias.

## Arquivos afetados

| Arquivo afetado | Componente (spec SDD) | Tipo | Severidade | Justificativa |
|-----------------|------------------------|------|-----------|---------------|
| `rag/models.py`, `rag/migrations/0001_initial.py` | `memory-rag.md` | componente-novo | LOW | Models de controle de ingestão/auditoria do novo app |
| `rag/leitura.py`, `rag/chunks.py` | `memory-rag.md` | componente-novo | LOW | Ingestão multi-formato → markdown → chunks |
| `rag/embeddings.py`, `rag/base_vetorial.py` | `memory-rag.md` | componente-novo | LOW | Embeddings ONNX em CPU + base vetorial ChromaDB |
| `rag/amostragem.py`, `rag/schema.py` | `memory-rag.md` | componente-novo | LOW | Amostragem e schema ontológico via LLM |
| `rag/extracao.py`, `rag/agregador.py` | `memory-rag.md` | componente-novo | LOW | Extração estrita + agregação map-reduce sem LLM |
| `rag/cypher.py`, `rag/neo4j.py`, `rag/indexacao_grafo.py` | `memory-rag.md` | componente-novo | LOW | Grafo Neo4j com MERGE idempotente e escopo |
| `rag/recuperador.py`, `rag/consulta_grafo.py`, `rag/geracao.py` | `memory-rag.md` | componente-novo | LOW | Recuperação híbrida e geração via roteador |
| `rag/servico.py`, `rag/pipeline.py` | `context-pipeline.md` | componente-novo | LOW | `recuperar_contexto` + `debug_pipeline` |
| `rag/llm.py` | `billing-byok.md` | componente-novo | LOW | Ponte obrigatória para `RoteadorLLM` (nunca chamada direta) |
| `rag/admin.py` | `memory-rag.md` | componente-novo | LOW | Gestão de documentos/consultas no admin |
| `rag/config.py`, `harness_base_pme/settings/base.py` | `prd.md` (infra) | componente-novo | LOW | Configuração do motor (Neo4j, ChromaDB) |
| `pyproject.toml`, `docker-compose.yml`, `.env.example` | `prd.md` (infra) | componente-novo | LOW | Deps e infraestrutura local (Neo4j Enterprise) |
| `rag/tests/test_models.py`, `test_ingestao.py`, `test_isolamento.py` | `verification.md` | componente-novo | LOW | Testes do app (14 no total, verdes) |

## Diff conceitual por componente

- **memory-rag:** adiciona motor GraphHíbrido independente. O app `rag` não
  importa `memoria` (decouplado); o `AgenteRag` lexical em `memoria/rag.py`
  permanece intacto.
- **context-pipeline / agent-runtime:** `recuperar_contexto` fica disponível
  como contrato Python; a integração de consumo fica para fatia seguinte.
- **billing-byok:** consumido via `RoteadorLLM`; nenhuma chamada direta a
  provedores. Nenhuma alteração no app `billing_byok`.
- **infra:** adiciona `docker-compose.yml` (Neo4j Enterprise 5.26.9 + APOC +
  GDS), variáveis de ambiente e dependências do motor.

## Preservadas

*(vazio — greenfield sem regras 🟢 de legado extraídas)*

## Modificadas

*(vazio — greenfield sem regras 🟢 alteradas/removidas)*