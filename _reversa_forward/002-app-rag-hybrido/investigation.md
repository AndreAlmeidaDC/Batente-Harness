# Investigation: App RAG Híbrido

> Identificador: `002-app-rag-hybrido`
> Data: `2026-08-19`
> Confidência: 🟢 CONFIRMADO, 🟡 INFERIDO, 🔴 LACUNA

## Objetivo da investigação

Subsidiar a decisão de portar o motor HybridRAG do livro para a app Django `rag`, com as adaptações exigidas pelo Harness (pt-br, multi-tenant, LGPD, roteador de provedores, embeddings em CPU).

## Fontes estudadas

- **Motor de referência (livro):** `H:\Meu Drive\nex2u.ia\Sandeco\RAG\05 - HybridRAG\05 - HybridRAG`
  - `index_vectorRAG.py` — ingestão vetorial (SemanticEncoder → ChromaDB).
  - `entities_generation/` — `read_files.py`, `chunks.py`, `semantic_encoder.py`, `semantic_clustering.py`, `schema_builder.py`, `entity_summarizer.py`.
  - `index_graphRAG.py` — amostragem → extração → agregação → Cypher → Neo4j.
  - `graphRAG/` — `entities_extractor.py`, `graph_aggregator.py`, `cypher_generator.py`, `cypher_executor.py`, `neo4j_connector.py`, `generation.py`.
  - `graph_query/graph_queries.py` — consultas de alto nível e resumos de comunidade.
  - `retriever.py`, `augmentation.py`, `hybrid_query.py` — recuperação híbrida.
  - `docker-compose.yml` — Neo4j Enterprise 5.26.9 + APOC + GDS.
  - `entities_types.json` — schema ontológico de exemplo.
- **Harness (código atual):** `memoria/rag.py` (AgenteRag lexical), `billing_byok/services/roteador.py` (RoteadorLLM), `multi_tenant/models.py`.
- **Livro (PDFs):** `H:\Meu Drive\nex2u.ia\Sandeco\RAG\RAG Versão Final.pdf`, `RAG Versão Final - branca.pdf`, `2026-02-25 - RAG.pdf`.

## Descobertas sobre o motor do livro

1. **Pipeline vetorial:** `ReadFiles` (markitdown) → `Chunks` (tamanho + overlap) → `SentenceTransformer` (`paraphrase-multilingual-MiniLM-L12-v2`) → ChromaDB PersistentClient.
2. **Schema ontológico:** `SemanticClustering` (MiniBatchKMeans + silhouette, amostra protótipo + diversidade) → `SchemaBuilder` (LLM extrai tipos de entidade/relação em JSON puro) → `entities_types.json`.
3. **Grafo:** `EntitiesExtractor` (LLM por chunk, schema estrito) → `GraphAggregator` (map-reduce sem LLM) → `CypherGenerator` (MERGE idempotente determinístico) → `CypherExecutor` (batches/transações) → Neo4j.
4. **Comunidades (local→global):** projeção GDS + Leiden (`communityId`), absorção de órfãos, resumo por comunidade via LLM salvo como `COMMUNITY-[:HAS_SUMMARY]->SUMMARY`.
5. **Recuperação:** `Retriever` (top-k vetorial) + resumos de comunidade → `Augmentation.generate_prompt` (pt-br/markdown) → `Generation` (LLM).
6. **Stack do engine:** chromadb≥1.4.1, google-genai, markitdown[all], neo4j≥6, numpy, openai, pandas, python-dotenv, scikit-learn, sentence-transformers, streamlit, tiktoken, unidecode. Python ≥3.12.

## Problemas identificados no motor do livro

1. **Chamada direta de LLM** (OpenAI/gemini) — viola o padrão do Harness (roteador + Vault). Precisa ser substituída por `billing_byok.services.roteador.RoteadorLLM`.
2. **Nomes em inglês** — exige tradução para pt-br (convenção do Harness).
3. **Sem isolamento multi-tenant** — grafo e coleção globais. Precisa prefixo de tenant/department e filtros.
4. **Bugs:** `index_graphRAG.py` `time.sleep` após `continue` (código morto); `summary_generate.py` chama `list_community_summaries()` inexistente; `GraphQuery` usa `rel._properties` (privado).
5. **`read_files.py` depende de diretório local** — a ingestão no Harness virá de upload (arquivo em storage) por departamento.
6. **ChromaDB vs pgvector:** o livro usa ChromaDB PersistentClient. Para baixo acoplamento e fidelidade ao motor, mantém-se ChromaDB na primeira fatia (pgvector como evolução).

## Alternativas avaliadas

| Alternativa | Veredito | Motivo |
|-------------|----------|--------|
| Portar ChromaDB como no livro | **adotada** | Fidelidade ao motor; baixo acoplamento; escopo por metadados |
| Trocar por pgvector desde já | descartada | Dependência no app `memoria`/PostgreSQL; mais código de adaptação |
| Usar LlamaIndex/LangChain (Opção B da ideação) | descartada | Decisão do usuário: motor próprio |
| Chamada LLM direta (como no livro) | descartada | Roteador + Vault do Harness é obrigatório |
| Grafo global sem escopo | descartada | LGPD e multi-tenant exigem isolamento |

## Padrões aplicáveis

- **GraphRAG local→global (Microsoft):** comunidades + resumos como índice semântico (fatia seguinte).
- **HybridRAG (Unity AI):** combinar vetor + grafo para precisão relacional.
- **Schema estrito + Cypher determinístico:** reduz custo e alucinação na construção do grafo.
- **Map-reduce sem LLM na agregação:** controle de custo e reprodutibilidade.

## Dúvidas abertas

- Corpus PME real de validação (a fornecer pelo usuário).
- Neo4j produção: self-hosted licenciado vs Aura (decisão de custo/operação).
- Integração `recuperar_contexto` com `context-pipeline` e `agent-runtime` (fatia seguinte).

---
Gerado por reversa-plan em 2026-08-19
Sessão: 002-app-rag-hybrido