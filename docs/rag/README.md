# RAG — Motor de Recuperação Híbrida (Vetor + Grafo)

> Batente — RAG sobre EpochDB (banco único: vetor + triplas de grafo)  
> Versão: 1.2 · Data: 01/12/2026  
> Parte da documentação de governança — [Índice Geral →](../governanca/README.md)

---

## 1. Visão Geral

O RAG (Retrieval-Augmented Generation) do Batente é um motor de
recuperação híbrida que combina:

- **Busca vetorial** (similaridade de embeddings) sobre chunks de documentos indexados
- **Grafo de conhecimento** (triplas sujeito-predicado-objeto extraídas dos documentos)
- **Geração aumentada** via LLM com citação de fontes

O banco único é o **EpochDB** (projeto brasileiro), que armazena vetores e
triplas de grafo no mesmo índice, isolado por tenant e namespace.

---

## 2. Arquitetura

```
Consulta do usuário
        │
        ▼
┌─────────────────┐
│  Embeddings     │  fastembed local (e5-large, 1024d) ou API externa
│  (consulta)     │  via POST /internal/embed/
└────────┬────────┘
         │
         ▼
┌─────────────────┐     ┌─────────────────┐
│  EpochDB        │     │  EpochDB        │
│  (vetor)        │     │  (grafo/multi_hop)
│  top-k por      │     │  entidades +    │
│  camada         │     │  relações       │
└────────┬────────┘     └────────┬────────┘
         │                       │
         └──────────┬────────────┘
                    ▼
          ┌─────────────────┐
          │  Re-ranking     │  MMR (Maximal Marginal Relevance)
          │  (diversidade)  │  evita chunks redundantes
          └────────┬────────┘
                   │
                   ▼
          ┌─────────────────┐
          │  Montagem do    │  Contexto: chunks + fontes + grafo
          │  contexto       │  max 6000 chars
          └────────┬────────┘
                   │
                   ▼
          ┌─────────────────┐
          │  LLM + System   │  Prompt com instrução de citação:
          │  Prompt         │  [fonte: DOCUMENTO, p. X]
          └─────────────────┘
```

---

## 3. Setup de Modelos (não bloqueante)

> ### ⚠️ Primeira execução: o modelo de embeddings é baixado na hora
>
> Na **primeira** chamada ao RAG (indexação de documento ou consulta com
> `intfloat/multilingual-e5-large`), o `fastembed` baixa o modelo de
> **~2,2 GB** da internet e o deixa em cache local. A chamada **fica parada
> esperando o download** — de alguns minutos (rede boa) a vários (rede
> lenta) — e só então responde.
>
> O que isso significa para quem está operando:
>
> - **Não é travamento.** A primeira indexação/consulta demora muito mais
>   que as seguintes; não mate o processo nem reinicie o serviço antes de
>   o log `Carregando modelo local: ...` terminar.
> - Precisa de **rede com acesso a `huggingface.co` /
>   `storage.googleapis.com`** e de **espaço em disco** no host.
> - Precisa de **paciência no primeiro boot útil** — se o `migrate`/`health`
>   já subiu, o RAG continua funcional para o resto do sistema; só a
>   primeira operação de RAG paga o custo.
> - Se a máquina não tiver rede, o boot **não** quebra (o carregamento é
>   lazy), mas a primeira indexação falha. Nesse caso, use um modelo de API
>   (`api_openai`, `api_cohere`, etc.) no `TenantRagConfig`.
>
> **Cache:** o `fastembed` guarda o modelo em
> `$FASTEMBED_CACHE_PATH` ou, por padrão, em `<tmp do sistema>/fastembed_cache`
> (ex.: `/tmp/fastembed_cache`). Em `/tmp`, o modelo é **perdido no reboot**
> e o download de 2,2 GB se repete. Para persistir, aponte o cache para um
> diretório estável antes de subir o processo:
>
> ```bash
> export FASTEMBED_CACHE_PATH=/var/lib/harness/fastembed
> ```
>
> Em Docker, esse caminho precisa estar em um **volume** (ou o download se
> repete a cada recriação do container). Para pré-baixar numa etapa de
> build/deploy, rode a carga uma vez com o mesmo `FASTEMBED_CACHE_PATH`:
>
> ```bash
> python -c "from fastembed import TextEmbedding; TextEmbedding(model_name='intfloat/multilingual-e5-large')"
> ```
>
> **Testes:** o E2E de embeddings
> (`rag/tests/test_e2e_embed_local.py`) roda **só** quando o modelo já está
> em cache; sem ele o teste é pulado com mensagem explicando o pré-download.
> Para deixar o próprio teste baixar, defina `RAG_E2E_BAIXAR_MODELO=1`
> (marcado como `slow`). O contrato do embedder é coberto sem modelo em
> `rag/tests/test_embedder_remoto.py`.

### 3.1 Carregamento lazy

O modelo de embeddings **não é pré-carregado** no boot do Django (`apps.py:ready()`).
Isso evita falha de inicialização quando não há disco ou rede suficiente para
baixar o modelo de 2,2 GB (`intfloat/multilingual-e5-large`).

O carregamento ocorre **lazy**, na primeira chamada a
`rag.embeddings.gerar_embeddings()`, com cache em memória após o sucesso.

### 3.2 Pré-carregamento opcional (apenas dev/teste)

Para pré-carregar no boot (somente ambientes de desenvolvimento com disco
suficiente), defina:

```bash
RAG_PRECARREGAR_MODELO=true
```

### 3.3 Modelos suportados

| Modelo | Tipo | Dimensão | Uso |
|--------|------|----------|-----|
| `intfloat/multilingual-e5-large` | Local (fastembed) | 1024 | Default, português |
| `api_openai` | API externa | 1024 | OpenAI text-embedding-3-large |
| `api_google` | API externa | 768 | Google Vertex AI |
| `api_anthropic` | API externa | 1024 | Anthropic |
| `api_cohere` | API externa | 1024 | Cohere embed-v4 |
| `api_huggingface` | API externa | 384 | HuggingFace Inference |

> ⚠️ Modelos de API exigem chave configurada no `TenantRagConfig` e passam
> pela política corporativa de processamento externo (fail-closed).

---
## Novidades do EpochDB 1.14.2

A atualização de `epochdb==1.11.2` para `epochdb==1.14.2` traz melhorias de precisão, performance e governança de memória:

| Recurso | Descrição | Impacto |
|---------|-----------|---------|
| **Wildcard `*` / `all`** | Consulta agregada em todos os namespaces de um tenant via `namespace="*"` ou `namespace="all"` | Agentes com permissão de "contexto pleno" veem todo o histórico do cliente, sem vazar entre tenants |
| **Namespaces aninhados** | Estrutura hierárquica `tenant/departamento/setor` com scoped API keys | Isolamento RBAC granular dentro de uma mesma PME (ex: RH não vê dados do Financeiro) |
| **Adaptive Query** | Roteamento automático da melhor estratégia de busca (vetorial, grafo, BM25, híbrido) via `AdaptiveRouter` | Maior precisão de recuperação sem decisão hardcoded no app |
| **Precisão-first retrieval** | Pool amplo de candidatos + rerank de precisão; `MAX_QUERY_K=50` | Recall mais assertivo com menos tokens de contexto para o LLM |
| **Decomposição de query** | Quebra automática de consultas complexas em sub-consultas | Melhor recuperação de perguntas multipartes |
| **Cold-tier BM25** | Busca por palavras-chave no tier frio (Parquet) como camada adicional | Busca híbrida vetorial + lexical |
| **Model pooling** | Cache compartilhado de embedder/extractor entre partições | Elimina carregamento duplicado (~600MB por tenant); evita OOM |

### Novos parâmetros de query

| Parâmetro | Default | Descrição |
|-----------|---------|-----------|
| `expand_hops` | 0 | Ativa busca multi-salto no grafo durante a consulta vetorial |
| `cold_search_mode` | — | Estratégia de busca no cold tier (vetorial, BM25, híbrido) |
| `context_window` | 0 | Propagação de parâmetros de contexto para o armazenamento |
| `MAX_QUERY_K` | 50 | Limite máximo de resultados por busca (evita monopolizar CPU de shards) |

### Isolamento mantido

Todas as novas funcionalidades preservam o isolamento rígido por tenant:
- **Wildcard `*`** só agrega dentro do mesmo tenant (nunca cruza fronteira entre PMEs)
- **Namespaces aninhados** validam que o caminho pertence ao tenant antes de qualquer consulta
- **Scoped API keys** restringem acesso a folhas ou sub-árvores específicas (HTTP 403 para partições não autorizadas)

### Política de IA

O EpochDB é infraestrutura de memória, não provedor LLM/tool/MCP/A2A. A Política de IA do tenant (fail-closed) **não foi alterada** — guardrails de provedores, tools, MCP, A2A, plugins e skills continuam intactos.

---


### 4.1 Defaults otimizados

| Parâmetro | Valor | Justificativa |
|-----------|-------|---------------|
| `RAG_CHUNK_TAMANHO` | 1200 caracteres | Chunks menores = melhor precisão de recuperação |
| `RAG_CHUNK_OVERLAP` | 20% | Sobreposição preserva contexto entre chunks adjacentes |
| `RAG_CHUNK_OVERLAP_TIPO` | percentual | Overlap escalável com o tamanho do chunk |
| `RAG_CHUNK_MODO` | caracteres | Divisão simples e previsível |

### 4.2 Modos de chunking

| Modo | Descrição |
|------|-----------|
| `caracteres` | Divisão por tamanho fixo de caracteres (default) |
| `paragrafos` | Divisão respeitando quebras de linha dupla |

### 4.3 Metadados enriquecidos por chunk

Cada chunk armazena:
- `documento` — nome do documento de origem
- `pagina` — número da página (se aplicável)
- `secao` — seção/capítulo de origem
- `trecho_inicio` / `trecho_fim` — posição no texto original
- `score` — pontuação de similaridade (quando disponível)

---

## 5. Recuperação Híbrida

### 5.1 Camadas de isolamento

| Camada | Namespace | Visibilidade |
|--------|-----------|-------------|
| `agente` | `agente:<id>` | Apenas o agente específico |
| `departamento` | `departamento:<id>` | Apenas o departamento |
| `empresa` | `empresa` | Todos os departamentos do tenant |

> Empresa é opt-in e desabilitada por padrão (T022). Departamento e agente
> exigem autorização explícita em `rag_camadas` do `AgentTemplate`.

### 5.2 Top-k por camada

Quando há múltiplas camadas, o top-k é distribuído:

```python
RAG_TOP_K_POR_CAMADA = {"agente": 8, "departamento": 6, "empresa": 6}
```

### 5.3 Threshold de similaridade

| Parâmetro | Default | Descrição |
|-----------|---------|-----------|
| `similaridade_minima` | 0.500 | Score mínimo para incluir um chunk |

Chunks com score abaixo do threshold são filtrados (exceto itens sem score,
que são mantidos).

### 5.4 Re-ranking MMR

Após a busca vetorial, aplica **Maximal Marginal Relevance (MMR)** para
diversificar resultados e evitar chunks redundantes:

| Parâmetro | Default | Descrição |
|-----------|---------|-----------|
| `RAG_MMR_HABILITADO` | True | Ativar re-ranking MMR |
| `RAG_MMR_LAMBDA` | 0.5 | 0 = só diversidade, 1 = só similaridade |
| `RAG_MMR_TOP_K_FINAL` | 8 | Número final de chunks após MMR |

---

## 6. Grafo de Conhecimento

As triplas (sujeito, predicado, objeto) são extraídas de cada chunk pelo
`ExtratorGrafo` e armazenadas em `metadata.triples` no EpochDB.

- **Extração**: LLM sugere relações, o extrator valida cada tripla
  (confiança, proveniência, versão do extrator)
- **Consulta**: `multi_hop` com 2 saltos no namespace do departamento
- **Fallback**: se o grafo estiver indisponível, a busca continua apenas vetorial

---

## 7. Citação de Fontes (Rastreabilidade)

O system prompt instrui o LLM a citar fontes:

```
Sempre que usar uma informação, cite a origem no formato
[fonte: NOME_DO_DOCUMENTO, p. PÁGINA].
Se o documento não tiver página, use [fonte: NOME_DO_DOCUMENTO].
```

No chat, as fontes utilizadas são exibidas em uma sanfona "Fontes utilizadas"
com:
- Documento e página/seção
- Trecho preview (primeiros 200 chars)
- Pontuação de relevância (score)
- Posição do trecho no documento original

---

## 8. Endpoints

| Endpoint | Método | Descrição |
|----------|--------|-----------|
| `POST /internal/embed/` | POST | Embedder proxy para o EpochDB (rede interna, token protegido) |
| `GET /compresa/dpia/` | GET | Relatório de Impacto (DPIA) — LGPD Art. 26 + PL 2338 Art. 8º |
| `GET /compresa/exportar/` | GET | Exportação de dados do tenant — LGPD Art. 18, II e V |

---

## 9. Auditoria e Compliance

| Tabela | Descrição | Retenção |
|--------|-----------|----------|
| `RagQueryLog` | Auditoria de consultas de recuperação | 90 dias (operacional) / 180 dias (auditoria) |
| `AgentTraceEvent` | Trace de execução com steps RAG | 90 dias / 180 dias |
| `RagDocumento` | Documentos indexados | Conforme retenção do tenant |
| `RagChunk` | Chunks indexados | Conforme retenção do tenant |

Cada consulta RAG registra: query, modo (vetor/grafo/hibrido), número de
resultados, duração em ms e origem da chamada.

---

## 10. Performance

| Otimização | Descrição |
|------------|-----------|
| Cache de modelos | Modelo local em cache por nome (compartilhado entre tenants) |
| Cache de consulta | Embeddings de consulta cacheados por tenant (TTL 1h) |
| Batch write | 1 escrita no DB por turno (antes 12) |
| GraphCache | Grafo compilado 1x por fingerprint de tools |
| MMR | Re-ranking evita chunks redundantes, reduz tokens desnecessários |

---

## 11. Critérios de Precisão

Para validar a qualidade do RAG, use `debug_pipeline()`:

```python
from rag.servico import debug_pipeline

resultado = debug_pipeline(departamento, "Qual é a política de reembolso?")
# Retorna contagens, amostras e tempos por etapa
```

Métricas acompanhadas:
- **Recall@k**: chunks recuperados vs. chunks relevantes
- **MRR**: Mean Reciprocal Rank da primeira resposta correta
- **nDCG**: Normalized Discounted Cumulative Gain
- **Precisão de fontes**: porcentagem de respostas com citação correta

---

## 12. LGPD e RAG

| Requisito LGPD | Implementação RAG |
|---------------|-------------------|
| Finalidade | Recuperação de contexto para resposta de IA |
| Necessidade | Só indexa documentos enviados pelo tenant |
| Segurança | Isolamento por tenant/namespace no EpochDB |
| Retenção | 90 dias operacional / 180 dias auditoria |
| Eliminação (Art. 15) | `limpar_retidos(tenant_id)` remove chunks e documentos |
| Anonimização (Art. 18, IV) | `anonymizar_logs()` remove employee_id e prompts após 90 dias |

---

## 13. Troubleshooting

| Sintoma | Causa provável | Solução |
|---------|---------------|---------|
| Primeira indexação/consulta muito lenta | Download inicial do modelo e5-large (~2,2 GB) | Espere o download terminar uma vez; persista o cache com `FASTEMBED_CACHE_PATH` |
| Boot falha sem disco/rede | Pré-carregamento do modelo e5-large | Use carregamento lazy (default) ou `RAG_PRECARREGAR_MODELO=true` com disco suficiente |
| Sem chunks retornados | Threshold muito alto ou nenhum documento indexado | Reduza `similaridade_minima` ou indexe documentos |
| Chunks redundantes | Sem MMR ou lambda muito alto | Verifique `RAG_MMR_HABILITADO=True` e `RAG_MMR_LAMBDA=0.5` |
| LLM não cita fontes | System prompt sem instrução | Verifique `PROMPT_SISTEMA` em `rag/geracao.py` |
| Erro de dimensão | Modelo com dimensão diferente de 1024 | Use modelo compatível com `DIMENSAO_VETORIAL=1024` |

---

*Documento mantido pelo time de governança e RAG. Alterações na configuração
de chunking, MMR ou modelos devem ser refletidas aqui e em `rag/config.py`.*