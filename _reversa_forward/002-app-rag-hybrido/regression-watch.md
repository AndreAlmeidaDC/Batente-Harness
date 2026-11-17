# Regras sob Vigilância — 002-app-rag-hybrido

> Feature: `002-app-rag-hybrido`

## Watch principal

| ID | Origem (arquivo, seção) | Regra esperada após mudança | Tipo de verificação | Sinal de violação |
|----|-------------------------|-----------------------------|---------------------|-------------------|
| W001 | `legacy-impact.md` — Armazenamento vetorial | ChromaDB removido; EpochDB é o único backend vetorial | `ausência` | `chromadb` aparece em imports, settings ou código do app `rag/` |
| W002 | `legacy-impact.md` — Grafo de conhecimento | Neo4j removido; EpochDB KG de triplas via `multi_hop` | `ausência` | `neo4j` aparece em imports, settings, compose ou código do app `rag/` |
| W003 | `legacy-impact.md` — Configurações removidas | `NEO4J_URI/USER/PASS`, `CHROMA_DB_PATH` ausentes | `ausência` | Qualquer uma dessas settings ainda lida ou definida |
| W004 | `legacy-impact.md` — Modelos preservados | `RagDocumento`, `RagChunk`, `RagQueryLog` continuam no control plane | `presença` | Modelos do app `rag` removidos ou sem campos de escopo tenant/department |
| W005 | `legacy-impact.md` — Isolamento | Recuperação com isolamento por department/tenant | `presença` | Busca sem filtro de tenant_id ou departamento |
| W006 | `legacy-impact.md` — Geração aumentada | Augmentation vetor+grafo → prompt via `RoteadorLLM` | `presença` | Geração sem uso do roteador de LLM ou sem contexto de recuperação |

## Observações (sem peso de regressão)

- A feature 002 foi entregue antes da migração para EpochDB (feature 009). Seus componentes ChromaDB/Neo4j foram substituídos, mas o control plane (modelos, serviço, auditoria, admin) permanece válido.

## Histórico de re-extrações

*Inicialmente vazio.*

## Arquivadas

*Inicialmente vazio.*
