# Roadmap: App RAG Híbrido (motor GraphHíbrido independente)

> Identificador: `002-app-rag-hybrido`
> Data: `2026-08-19`
> Requirements: `_reversa_forward/002-app-rag-hybrido/requirements.md`
> Confidência: 🟢 CONFIRMADO, 🟡 INFERIDO, 🔴 LACUNA

## 1. Resumo da abordagem

Criar a app Django `rag` como componente novo, independente e de baixo acoplamento, portando o pipeline do engine HybridRAG do livro (`H:\Meu Drive\nex2u.ia\Sandeco\RAG\05 - HybridRAG\05 - HybridRAG`) para a stack pt-br do Harness. O motor tem três camadas: (1) **ingestão vetorial** (ler arquivos → markdown → chunks → embeddings em CPU via fastembed/ONNX → ChromaDB); (2) **grafo de conhecimento** (amostragem semântica → schema ontológico via LLM → extração de entidades/relações → agregação → Cypher determinístico idempotente → Neo4j real); (3) **recuperação híbrida e geração** (top-k vetorial + consulta ao grafo → augmentation → resposta via roteador de provedores do Harness). Cada etapa expõe `debug_pipeline` para validação por debug. A primeira fatia entrega o valor central (vetor + grafo + geração); comunidades Leiden + resumos LLM e o funil Router/CRAG ficam como premissa para fatias seguintes. Áudio/vídeo transcrito fica fora (não-objetivo declarado).

## 2. Princípios aplicados

| Princípio | Como a feature se relaciona | Status |
|-----------|------------------------------|--------|
| Alta coesão, baixo acoplamento | App `rag` não importa `memoria`; expõe interface de serviço própria (`recuperar_contexto`) | respeita |
| Código, nomes e docstrings em pt-br | Todos os módulos novos do app em pt-br | respeita |
| Código impõe, Prompt sugere | Escopo por departamento imposto em código (filtros no ORM/ChromaDB/Cypher), nunca no prompt | respeita |
| Django é inegociável | App Django registrada em `INSTALLED_APPS` | respeita |

## 3. Decisões técnicas

| ID | Decisão | Justificativa | Alternativas descartadas | Confidência |
|----|---------|----------------|--------------------------|-------------|
| D-01 | Criar app `rag` independente (não depende nem é importada por `memoria`) | Decisão do usuário: componente novo que compõe o Harness, contexto para qualquer modelo | sub-pasta em `memoria` | 🟢 |
| D-02 | Base vetorial: ChromaDB PersistentClient, coleção com metadados de tenant/department | Motor do livro já usa ChromaDB; portabilidade e baixo acoplamento; escopo por departamento via filtro de metadados | pgvector, DB externo | 🟡 |
| D-03 | Embeddings: modelo multilíngue ONNX via `fastembed` (`intfloat/multilingual-e5-small`), em CPU | Restrição dura do usuário (sem GPU); modelo multilíngue pt-br; fastembed (ONNX) roda sem torch, viável no espaço de disco atual | sentence-transformers (exige torch, sem espaço de disco); OpenAI embeddings (custo/rede) | 🟢 |
| D-04 | Grafo: Neo4j real via driver Bolt, docker-compose Enterprise 5.26.9 com plugins APOC + GDS | Decisão do usuário (Neo4j real); engine do livro | stub, SQL puro | 🟢 |
| D-05 | Extração de entidades via LLM com schema estrito (`entities_types.json`) + `GraphAggregator` sem LLM + `CypherGenerator` determinístico idempotente (MERGE) | Fiel ao livro; reduz custo e garante reprodutibilidade | LLM por relação, Cypher gerado por LLM | 🟡 |
| D-06 | LLM do motor via roteador de provedores do Harness (`billing_byok.services.roteador.RoteadorLLM`) | Premissa da dúvida do requirements; nunca chamada direta OpenAI/gemini; chaves via Vault | chamada direta do livro | 🟡 |
| D-07 | Isolamento multi-tenant no grafo: prefixo de tenant/department nos nós + filtro Cypher | Premissa da dúvida do requirements; LGPD e multi-tenant | um grafo global sem escopo | 🟡 |
| D-08 | Recuperação híbrida: top-k vetorial + consulta ao grafo (entidade/relação) + geração com augmentation | Valor central do job to be done | só vetor, só grafo | 🟢 |
| D-09 | Observabilidade por etapa: `debug_pipeline` retorna saída estruturada (contagens, amostras, tempos) | Critério de pronto declarado pelo usuário | logs textuais soltos | 🟢 |
| D-10 | Primeira fatia: comunidades Leiden + resumos LLM e Router/CRAG ficam para fatias seguintes | Premissa da dúvida do requirements; reduz escopo da entrega inicial sem perder valor central | incluir tudo na primeira fatia | 🟡 |

## 4. Premissas

| Premissa | Origem (`requirements.md` seção) | Risco se errada |
|----------|----------------------------------|-----------------|
| Corpus PME real de validação será fornecido pelo usuário; enquanto não chegar, validar com corpus de teste local (PDF + planilha de exemplo) | Seção 10 | Motor calibrado em corpus errado |
| Schema ontológico: global com prefixo de tenant/department nos nós e filtros Cypher | Seção 10 | Duplicação de entidades entre tenants se prefixo não for aplicado em toda consulta |
| LLM do motor via roteador `billing_byok` (nunca direto) | Seção 10 | Vazamento de chaves se alguém reverte para chamada direta |
| Neo4j em produção: self-hosted com licença (Aura como evolução) | Seção 10 | Custo operacional se licença Enterprise não for planejada |
| Comunidades Leiden + resumos LLM e Router/CRAG em fatias seguintes | Seção 10 (MoSCoW Should) | Funil completo adiado; precisão relacional menor na primeira fatia |

## 5. Delta arquitetural

| Componente | Arquivo de origem no legado | Tipo de mudança | Resumo |
|------------|------------------------------|-----------------|--------|
| `rag` (novo) | `_reversa_sdd/sdd/memory-rag.md` | componente-novo | Motor GraphHíbrido independente: ingestão, grafo Neo4j, recuperação híbrida, geração |
| `memory-rag` (`memoria`) | `_reversa_sdd/sdd/memory-rag.md` | contrato-novo (parcial) | Não muda; ganha consumidor opcional (o `rag` não depende dela) |
| `context-pipeline` | `_reversa_sdd/sdd/context-pipeline.md` | contrato-novo (parcial) | Poderá consumir `recuperar_contexto` do app `rag` (integração em fatia seguinte) |
| `agent-runtime` | `_reversa_sdd/sdd/agent-runtime.md` | contrato-novo (parcial) | Poderá invocar `recuperar_contexto` (integração em fatia seguinte) |

## 6. Delta no modelo de dados

- Resumo das mudanças: o app `rag` cria seus próprios models Django (`RagDocumento`, `RagChunk`, `RagQueryLog`) com escopo por `Department`, reutilizando `multi_tenant.Department` como FK. O grafo vive no Neo4j (nós com `tenant_id`/`department_id`, relações com `strength`/`count`). A base vetorial vive no ChromaDB com metadados de escopo.
- Detalhe completo em: `_reversa_forward/002-app-rag-hybrido/data-delta.md`

## 7. Delta de contratos externos

| Contrato | Tipo | Arquivo de detalhe |
|----------|------|--------------------|
| Serviço `recuperar_contexto` | Python (função pública) | `_reversa_forward/002-app-rag-hybrido/interfaces/motor-rag.md` |
| Neo4j (driver Bolt) | Banco | `_reversa_forward/002-app-rag-hybrido/interfaces/motor-rag.md` |

## 8. Plano de migração

1. Criar app `rag` (startapp) e registrar em `INSTALLED_APPS` + `requirements`/`pyproject.toml` (deps: chromadb, fastembed, neo4j, scikit-learn, tiktoken, unidecode, markitdown).
2. Adicionar docker-compose do Neo4j (Enterprise 5.26.9 + APOC + GDS) e subir local.
3. Implementar módulos de ingestão, grafo, recuperação e geração (pt-br).
4. Gerar migrações do app `rag` e rodar testes.
5. Rodar `debug_pipeline` em corpus de teste e validar etapa a etapa.

## 9. Riscos e mitigações

| Risco | Impacto | Probabilidade | Mitigação |
|-------|---------|---------------|-----------|
| Grafo poluído por schema não respeitado | alto | médio | Schema estrito + validação do snapshot antes do Cypher |
| Neo4j indisponível em dev (licença/porta) | médio | médio | docker-compose versionado; teste de conexão no onboarding |
| Embeddings em CPU lentos em corpus grande | médio | baixo | Chunking com overlap; batch encoding; corpus de teste pequeno na 1ª fatia |
| Duplicação de entidades entre tenants | médio | médio | Prefixo de tenant/department nos nós + filtro Cypher em toda consulta |
| Egress de dados pessoais via LLM | alto | baixo | Roteador com Vault; egress coberto pelo `filtro_saida.py` (integração em fatia seguinte) |

## 10. Critério de pronto

- [ ] Todas as ações do `actions.md` marcadas `[X]`
- [ ] `python manage.py check` limpo
- [ ] `uv run python -m pytest` com testes do app `rag` verdes
- [ ] `debug_pipeline` retorna saída por etapa (chunks, embeddings, schema, entidades, recuperação, resposta)
- [ ] Recuperação híbrida responde perguntas-teste sobre corpus real com fonte citada
- [ ] Isolamento cross-department: consulta em departamento B não retorna conhecimento de A + log de segurança
- [ ] `regression-watch.md` gerado

## 11. Histórico de alterações

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-08-19 | Versão inicial gerada por `/reversa-plan` | reversa |
| 2026-08-19 | D-03 alterado: sentence-transformers → fastembed (ONNX, sem torch) por limite de espaço em disco | reversa-coding |