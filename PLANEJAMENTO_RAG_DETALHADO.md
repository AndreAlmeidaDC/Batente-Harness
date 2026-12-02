# Planejamento Detalhado — RAG (EpochDB + Vetor + Grafo)

## 1. Estado Atual

| Componente | Implementação | Limite |
|------------|--------------|--------|
| Backend vetorial | EpochDB (único, feature 009) | Sem score público comparável |
| Embeddings | fastembed local (e5-large, 1024d) ou API externa | Pré-carregamento no `apps.py:ready()` bloqueia boot sem disco/rede |
| Chunking | Caracteres/parágrafos, tamanho + overlap por tenant | Default 5000 chars / 10% overlap — chunks grandes demais |
| Recuperação | União de camadas (empresa/departamento/agente), top-20, threshold 0.500 | Sem re-ranking, sem diversidade (MMR), intercalação simples por posição |
| Grafo | Triplas em `metadata.triples` do EpochDB (multi_hop, 2 saltos) | Não há score de confiança exposto na UI |
| Geração | Contexto montado (chunks + entidades + relações) → LLM | Não cita chunk específico por trecho na resposta do chat |
| Setup | Modelo pré-carregado em `RagConfig.ready()` | Falha silenciosa em disco insuficiente; não há fallback |

## 2. Melhorias a Implementar

### A. Setup de modelos (não bloquear boot)

| Item | Ação | Prioridade |
|------|------|------------|
| Carregamento lazy do modelo | Mover pré-carregamento de `ready()` para primeira chamada, com cache | Alta |
| Timeout no download | Adicionar timeout e fallback para modelo menor se o default falhar | Alta |
| Variável `RAG_MODELO_STARTUP` | Controlar se pré-carrega no boot (default: false em produção) | Média |

### B. Precisão do RAG

| Item | Ação | Prioridade |
|------|------|------------|
| Re-ranking com MMR (Maximal Marginal Relevance) | Após busca vetorial, aplicar MMR para diversificar resultados e evitar chunks redundantes | Alta |
| Chunk menor + overlap maior | Default: 1200 chars, 20% overlap (melhor contexto local) | Alta |
| Threshold adaptativo | Permitir tenant ajustar; expor métricas de precisão | Média |
| Boost por recência | Priorizar chunks de documentos mais recentes | Média |
| Debug de pipeline (Recall@k) | Endpoint/admin para validar qualidade com corpus de teste | Média |

### C. Rastreamento de chunks (origem + trecho)

| Item | Ação | Prioridade |
|------|------|------------|
| Metadados enriquecidos no chunk | document_name, página, seção, trecho (início/fim no documento) | Alta |
| Citação na resposta do LLM | System prompt instrui o LLM a citar `[fonte: documento, p. X]` | Alta |
| Exibição no chat frontend | Mostrar "Fontes utilizadas" com trecho, documento, página | Alta |
| Link para documento original | Se disponível, link para visualizar o documento fonte | Média |

### D. Performance

| Item | Ação | Prioridade |
|------|------|------------|
| Cache de consultas frequentes | Cache de embeddings de consulta por tenant (TTL 1h) | Média |
| Paralelização vetor + grafo | Buscar vetor e grafo em paralelo (threads) | Média |
| Top-k por camada | Distribuir top-k entre camadas (ex: 8 agente + 6 depto + 6 empresa) | Média |

## 3. Implementação

Serão criados/alterados os seguintes arquivos:

1. `rag/apps.py` — Carregamento lazy, não bloqueante
2. `rag/config.py` — Novas defaults de chunking (1200 chars, 20% overlap)
3. `rag/recuperador.py` — Adicionar re-ranking MMR, top-k por camada
4. `rag/chunks.py` — Adicionar metadados de página/seção ao chunk
5. `rag/geracao.py` — System prompt com instrução de citação de fontes
6. `rag/servico.py` — Expor `fontes_detalhadas` com origem dos chunks
7. `agente_runtime/grafo/react_loop_helpers.py` — Passar fontes para o trace da sessão
8. `interface_no_code/templates/chat_agente.html` — Exibir "Fontes utilizadas" na sanfona
9. `interface_no_code/views/chat.py` — Incluir fontes no contexto do template

## 4. Critérios de Sucesso

- [ ] Boot do Django não falha por falta de disco/rede (modelo carrega lazy)
- [ ] Chunks retornam com `document_name`, `pagina`, `trecho_inicio`, `trecho_fim`
- [ ] Resposta do chat exibe "Fontes utilizadas" com documento e trecho
- [ ] System prompt instrui LLM a citar `[fonte: documento, p. X]`
- [ ] `ruff check` e `ruff format --check` passam
- [ ] Testes de compliance continuam verdes (10/10)