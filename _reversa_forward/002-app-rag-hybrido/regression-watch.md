# Regression Watch: App RAG Híbrido

> Identificador: `002-app-rag-hybrido`
> Data: `2026-08-19`

> **Cenário greenfield**: sem regras 🟢 extraídas de código existente, o
> watch principal fica vazio. Os RFs implementados constam em "Observações"
> sem peso de regressão — ganham peso quando uma futura extração `/reversa`
> sobre o código novo os confirmar como 🟢.

## Watch

| ID | Origem (arquivo, seção) | Regra esperada após mudança | Tipo de verificação | Sinal de violação |
|----|--------------------------|-----------------------------|---------------------|-------------------|
| *(vazio)* | | | | |

## Observações (RFs implementados, sem peso de regressão)

| Origem (spec) | Observação |
|---------------|------------|
| `memory-rag.md` | RF-01: ingestão multi-formato → markdown → chunks (ChromaDB) |
| `memory-rag.md` | RF-02: embeddings ONNX em CPU (fastembed `intfloat/multilingual-e5-small`) |
| `memory-rag.md` | RF-03: schema ontológico estrito em `rag/schema/entities_types.json` |
| `memory-rag.md` | RF-04: extração de entidades/relações via LLM por chunk |
| `memory-rag.md` | RF-05: agregação map-reduce sem LLM (snapshot) |
| `memory-rag.md` | RF-06: grafo Neo4j com MERGE idempotente e escopo tenant/department |
| `memory-rag.md` | RF-07: recuperação híbrida (vetor + grafo) |
| `memory-rag.md` | RF-08: geração via roteador `billing_byok` (nunca chamada direta) |
| `context-pipeline.md` | RF-09: `recuperar_contexto` com fallbacks graciosos |
| `memory-rag.md` | RF-10: `debug_pipeline` por etapa (critério de pronto do usuário) |
| `memory-rag.md` | RF-11: auditoria via `RagQueryLog` |
| `memory-rag.md` | RF-12: isolamento cross-department/cross-tenant em código |
| `verification.md` | RF-13 (Should): comunidades Leiden + Router/CRAG adiados para fatias seguintes |

## Histórico de re-extrações

*(vazio — será preenchido quando `/reversa` rodar novamente sobre o código novo)*

## Arquivadas

*(vazio)*