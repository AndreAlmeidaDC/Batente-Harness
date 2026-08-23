# Requirements: App RAG Híbrido (motor GraphHíbrido independente)

> Identificador: `002-app-rag-hybrido`
> Data: `2026-08-19`
> Pasta da extração reversa: `_reversa_sdd/`
> Confidência: 🟢 CONFIRMADO, 🟡 INFERIDO, 🔴 LACUNA / DÚVIDA

## 1. Resumo executivo

Nova app Django `rag`, componente independente e de baixo acoplamento que compõe o Harness, responsável pelo motor de RAG GraphHíbrido (CAG — Context-Aware Generation — + Vetor + Grafo). Porta o pipeline do engine HybridRAG do livro para o Django: ingestão multi-formato, embeddings em CPU, base vetorial, extração de schema + entidades em grafo Neo4j real, recuperação híbrida e geração, com observabilidade de debug em cada etapa. Não substitui a app `memoria` — é contexto novo para qualquer modelo.

## 2. Contexto a partir do legado

| Fonte | Trecho relevante | Confidência |
|-------|------------------|-------------|
| `_reversa_sdd/brainstorms/001-harness-internals/pre-spec.md#Escopo mínimo da primeira entrega` | Portar o pipeline do engine HybridRAG para a app Django `rag`: ingestão multi-formato, embeddings CPU, base vetorial, extração de schema + entidades no Neo4j, recuperação híbrida e geração, com debug em cada etapa | 🟢 |
| `_reversa_sdd/brainstorms/001-harness-internals/pre-spec.md#Restrições ativas` | Django inegociável; `uv`; pt-br; multi-tenant e LGPD; Neo4j real; embeddings sem GPU; app de baixo acoplamento | 🟢 |
| `_reversa_sdd/brainstorms/001-harness-internals/decision.md#Decisão do usuário` | Opção A — motor próprio com base no engine HybridRAG do livro, como nova app `rag` independente, com ajustes finos ao longo do tempo | 🟢 |
| `_reversa_sdd/sdd/memory-rag.md#7. Requisitos Não-Funcionais` | Busca escopada ao departamento; documentos com dados pessoais tratados (LGPD); 100% das consultas auditadas | 🟢 |
| `_reversa_sdd/sdd/agent-runtime.md#10. Integrações e Dependências` | O runtime de agente invoca a recuperação de conhecimento; o app `rag` será uma dependência opcional e independente | 🟡 |
| `_reversa_sdd/sdd/context-pipeline.md#6.1 Requisitos Principais` | Camada de memória recuperada entra no contexto do agente; o motor híbrido alimenta essa camada | 🟡 |
| `_reversa_sdd/prd.md#4. Escopo (in)` | Memória e Agentic RAG fazem parte do MVP; o app `rag` é a evolução do motor de recuperação | 🟡 |

## 3. Personas e cenários de uso

| Persona | Objetivo | Cenário-chave |
|---------|----------|---------------|
| funcionario-subagente | Obter respostas confiáveis e auditáveis do agente sem depender de especialista técnico | Pergunta sobre política/preço da empresa em múltiplos formatos (PDF, planilha, site); resposta vem do motor híbrido com fonte citada |
| supervisor-multiagente | Confiar nas ações do agente via governança | Visualiza no debug/relatório cada etapa do pipeline híbrido (chunks, embeddings, entidades, recuperação) |
| super-admin | Diferenciar o produto por precisão semântica e relacional | Demonstra o motor GraphHíbrido a um prospect PME sobre dados reais do cliente |

## 4. Regras de negócio novas ou alteradas

1. **RN-01:** O motor híbrido é um componente independente (`app rag`), separado da `memoria`; ele fornece contexto novo para qualquer modelo, sem substituir a memória episódica existente. 🟢
   - Origem no legado: `_reversa_sdd/brainstorms/001-harness-internals/pre-spec.md#Caminho escolhido`
   - Tipo: nova
2. **RN-02:** A recuperação híbrida é escopada ao departamento da sessão — nunca retorna conhecimento de outro departamento/tenant. 🟢
   - Origem no legado: `_reversa_sdd/sdd/memory-rag.md#RF-07`
   - Tipo: alterada (estendida do `memory-rag` para o grafo e a base vetorial do app `rag`)
3. **RN-03:** Dados pessoais indexados no grafo/vetor seguem LGPD: consentimento, minimização e egress coberto pelo `permissoes/filtro_saida.py`. 🟢
   - Origem no legado: `_reversa_sdd/sdd/memory-rag.md#RNF-04`
   - Tipo: nova
4. **RN-04:** Embeddings são gerados em CPU no deploy (sem GPU obrigatória). 🟢
   - Origem no legado: `_reversa_sdd/brainstorms/001-harness-internals/pre-spec.md#Restrições ativas`
   - Tipo: nova
5. **RN-05:** Cada etapa do pipeline é observável em modo debug (chunks, embeddings, schema, entidades, recuperação, resposta) para validação de qualidade. 🟢
   - Origem no legado: `_reversa_sdd/brainstorms/001-harness-internals/pre-spec.md#Critério de pronto`
   - Tipo: nova

## 5. Requisitos Funcionais

| ID | Requisito | Prioridade | Critério de aceite | Confidência |
|----|-----------|------------|--------------------|-------------|
| RF-01 | Criar a app Django `rag` como componente independente e de baixo acoplamento (não depende de `memoria`; não é importada por ela) | Must | App registrada em `INSTALLED_APPS`; import de `memoria` ausente no código do app | 🟢 |
| RF-02 | Ingerir documentos multi-formato (PDF, planilha, site, texto) via leitor de arquivos → markdown | Must | PDF e CSV/XLSX convertidos para markdown com chunking (tamanho + overlap) | 🟡 |
| RF-03 | Gerar embeddings em CPU com modelo multilíngue e persistir em base vetorial | Must | Chunks indexados na coleção com embeddings e metadados (fonte, chunk_id) | 🟡 |
| RF-04 | Extrair schema ontológico (tipos de entidade e relação) via LLM a partir de amostra semântica balanceada | Must | `entities_types.json` gerado com tipos e descrições | 🟡 |
| RF-05 | Extrair entidades e relações por chunk respeitando o schema estrito | Must | Extração JSON por chunk sem invenção fora dos tipos declarados | 🟡 |
| RF-06 | Persistir entidades, relações e claims no Neo4j real via Cypher determinístico idempotente (MERGE) | Must | Nós/relações criados no Neo4j; re-execução não duplica | 🟡 |
| RF-07 | Executar recuperação vetorial (top-k) sobre a base de chunks | Must | Top-k retorna trechos relevantes com origem | 🟢 |
| RF-08 | Executar recuperação no grafo (consultas por entidade/relação e resumos de comunidade) | Must | Consulta retorna nós/relações relacionadas à pergunta | 🟡 |
| RF-09 | Combinar vetor + grafo no prompt de geração (augmentation) e gerar resposta | Must | Resposta em pt-br/markdown fundamentada nos chunks e no grafo | 🟡 |
| RF-10 | Expor observabilidade de debug em cada etapa do pipeline (`debug_pipeline`) | Must | Saída estruturada por etapa com contagens e amostras | 🟢 |
| RF-11 | Escopar recuperação vetorial e do grafo ao departamento da sessão | Must | Query com filtro de departamento; cross-department retorna vazio + log de segurança | 🟢 |
| RF-12 | Registrar cada consulta de recuperação em log de auditoria (query, resultados, duração) | Must | RagQueryLog gravado a cada consulta | 🟢 |
| RF-13 | Expor interface de serviço (`recuperar_contexto`) consumível pelo `context-pipeline` e por qualquer modelo | Must | Função pública retorna contexto formatado (chunks + grafo) | 🟢 |

## 6. Requisitos Não Funcionais

| Tipo | Requisito | Evidência ou justificativa | Confidência |
|------|-----------|----------------------------|-------------|
| Desempenho | Embeddings em CPU; indexação de um corpus PME de teste em minutos (não horas) | Restrição dura do usuário: sem GPU obrigatória | 🟢 |
| Segurança | Recuperação escopada ao departamento; egress coberto pelo `filtro_saida.py`; dados pessoais com LGPD | `memory-rag.md#RNF-03/RNF-04`; `pre-spec.md#Restrições ativas` | 🟢 |
| Observabilidade | Debug de cada etapa do pipeline verificável externamente | `pre-spec.md#Critério de pronto` | 🟢 |
| Portabilidade | App `rag` substituível/independente; baixo acoplamento com `memoria` e `agente_runtime` | Decisão do usuário (componente independente) | 🟢 |
| Operação | Neo4j real com plugins APOC + GDS (docker-compose); conexão via driver Bolt | Engine do livro (docker-compose Neo4j Enterprise 5.26.9) | 🟡 |

## 7. Critérios de Aceitação

```gherkin
Cenário: Pipeline completo em corpus real
  Dado um corpus PME real (PDF + planilha + site) cadastrado
  Quando executo o pipeline de indexação (vetor + grafo) no escopo do departamento
  Então os chunks estão na base vetorial com embeddings
  E as entidades/relações estão no Neo4j sem duplicação por tenant
  E a função debug_pipeline retorna saída por etapa

Cenário: Recuperação híbrida responde pergunta real
  Dado um corpus indexado
  Quando um funcionário do departamento faz uma pergunta típica do negócio
  Então a resposta vem fundamentada nos chunks e no grafo, em pt-br/markdown

Cenário: Isolamento entre departamentos
  Dado conhecimento indexado no departamento A
  Quando uma consulta é feita no escopo do departamento B
  Então nenhum chunk/nó do departamento A é retornado
  E um log de segurança registra a tentativa cross-department

Caso negativo: Schema não respeitado na extração
  Dado uma extração de entidades fora do schema declarado
  Quando o snapshot é gerado
  Então o item é descartado ou marcado para revisão, sem entrar no grafo
```

## 8. Prioridade MoSCoW

| Item | MoSCoW | Justificativa |
|------|--------|---------------|
| RF-01 (app independente) | Must | Decisão estrutural do usuário; base de tudo |
| RF-02..RF-06 (indexação) | Must | Sem ingestão não há motor |
| RF-07..RF-09 (recuperação híbrida) | Must | Entrega o valor central (precisão semântica + relacional) |
| RF-10 (debug_pipeline) | Must | Critério de pronto declarado pelo usuário |
| RF-11 (escopo departamento) | Must | LGPD e multi-tenant obrigatórios |
| RF-12 (auditoria) | Must | Harness é auditável por definição |
| RF-13 (interface de serviço) | Should | Consumo pelo context-pipeline é evolução; interface pode nascer privada |
| Detecção de comunidades (GDS Leiden) + Router/CRAG | Should | Funil completo é evolução da primeira fatia (dúvida em aberto) |

## 9. Esclarecimentos

> Nenhuma sessão de dúvidas registrada ainda. Rode `/reversa-clarify` quando houver `[DÚVIDA]` pendente.

## 10. Lacunas

- 🔴 [DÚVIDA] Qual será o corpus real PME de validação do teste barato da premissa (indexar e medir duplicação/contradições/cobertura)?
- 🔴 [DÚVIDA] O schema ontológico (`entities_types.json`) será por-tenant, por-departamento ou global com prefixo de tenant nos nós?
- 🔴 [DÚVIDA] O roteador de provedores do Harness (`billing_byok/roteador.py`) substitui a chamada direta OpenAI/gemini do motor do livro, mantendo extração de schema e resumo de comunidades no provedor configurado?
- 🔴 Lacuna: Neo4j em produção — instância gerenciada (Aura) vs self-hosted com licença (quem paga/opera). Registrada em `pre-spec.md`.
- 🔴 Lacuna: detecção de comunidades (GDS Leiden) + resumos LLM e o funil Router/CRAG entram na primeira fatia ou em fatias seguintes. Registrada em `pre-spec.md`.

## 11. Histórico de alterações

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-08-19 | Versão inicial gerada por `/reversa-requirements` a partir de `pre-spec.md` e `decision.md` da sessão 001-harness-internals | reversa |