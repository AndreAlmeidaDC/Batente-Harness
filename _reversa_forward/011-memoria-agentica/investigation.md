# Investigação — memoria_agentica

> Identificador: `011-memoria-agentica`
> Data: `2026-11-17`

## 1. Alternativas avaliadas

### 1.1 Storage de memória

| Alternativa | Prós | Contras | Decisão |
|-------------|------|---------|---------|
| EpochDB 1.11.2 (já no projeto) | Banco único do RAG (feature 009), isolamento por tenant, HNSW + KG + BM25 | API parcial no `RemoteEpochDB` síncrono | ✅ Selecionada |
| ChromaDB + pgvector + Neo4j | Maturidade, ecossistema | Removidos na feature 009 (banco único) | ❌ Descartado |
| Mem0 / Zep / MemGPT | Recursos avançados de memória | Novas dependências, não alinhado com stack do projeto | ❌ Descartado |

### 1.2 Working Memory backend

| Alternativa | Prós | Contras | Decisão |
|-------------|------|---------|---------|
| `state_data` da `AgentSession` + cache Django (`memoria_working:{sessao_id}`) | Isolamento por sessão → tenant, consistência multiprocesso, TTL 24h | Volátil (cache pode expirar) | ✅ Selecionada |
| EpochDB L1 (RAM) | Persistente, busca vetorial | Latência desnecessária para working memory volátil | ❌ Descartado |
| Apenas `state_data` (sem cache) | Simples | Não consiste entre workers Celery | ❌ Descartado |

### 1.3 Dreaming scheduling

| Alternativa | Prós | Contras | Decisão |
|-------------|------|---------|---------|
| Celery beat diário (3h) | Já configurado no Compose, não compete com execução | Requer `celery-beat` ativo | ✅ Selecionada |
| Dreaming síncrono no fim da sessão | Simples | Aumenta latência da sessão | ❌ Descartado |
| Dreaming sob demanda (manual) | Controle total do usuário | Não é automatizado | ⚠️ Como opção adicional (dreaming_frequencia="manual") |

### 1.4 `dreaming_budget_tokens`

| Alternativa | Prós | Contras | Decisão |
|-------------|------|---------|---------|
| Integrado a `billing_byok` + monitoramento por agente | Custo real por tenant, granularidade por agente | Requer integração com `billing_byok` | ✅ Selecionada |
| Apenas rastreamento interno | Simples | Sem cobrança, sem visibilidade de custo | ❌ Descartado |
| Sem orçamento | Sem limite de gasto | Risco de custo ilimitado | ❌ Descartado |

### 1.5 UI de configuração

| Alternativa | Prós | Contras | Decisão |
|-------------|------|---------|---------|
| Integrada à UX existente (escopo hierárquico como RAG) | Consistente com o legado, menos trabalho | Pode ficar poluída se muitas opções | ✅ Selecionada |
| Página dedicada (`/memoria/configurar`) | Foco total na memória | Nova página, nova navegação | ❌ Descartado (v1) |
| Apenas admin Django | Rápido de implementar | Não amigável para supervisor de tenant | ❌ Descartado |

### 1.6 Benchmarks CS329Z

| Alternativa | Prós | Contras | Decisão |
|-------------|------|---------|---------|
| Relatório banch do projeto | Referência de qualidade, rastreamento de regressão | Não é teste automático de CI | ✅ Selecionada |
| Teste de CI com fail/pass | Detecção automática de regressão | Pode gerar falsos positivos, aumenta tempo de CI | ❌ Descartado (v1) |
| Não implementar | Sem trabalho adicional | Sem métrica de qualidade de memória | ❌ Descartado |

## 2. Fontes externas e padrões

| Fonte | Tipo | Contribuição |
|-------|------|--------------|
| Stanford CS329Z — Lecture 7 | Curso acadêmico | 4 tipos de memória (CoALA), 4 padrões de arquitetura, benchmarks (LoCoMo, PersonaMem, LongMemEval) |
| Anthropic — "The components of agent memory" | Artigo de pesquisa | 4 camadas (transcripts → notes → representations → injected context), dreaming offline |
| EpochDB 1.11.2 | Biblioteca Python | Tiered HNSW (L1/L2), KG, BM25, RRF, SKILL atoms, `propose()` two-phase commit |
| `_reversa_sdd/memoria_agentica/requirements.md` | SDD do projeto | 4 camadas CoALA, EpochDB storage único, dreaming offline |
| `_reversa_sdd/memoria_agentica/design.md` | SDD do projeto | `EpochAdapter` mapeado contra API real, gate fail-closed, estratégia de sincronização |

## 3. Padrões aplicáveis

- **CoALA framework**: 4 camadas (Working, Episodic, Semantic, Procedural) com comunicação via eventos.
- **EpochDB como fonte da verdade**: Django modelos são espelhos para auditoria; gravação falha fechado se EpochDB indisponível.
- **Isolamento por tenant**: `metadados_escopo()` / `filtros_escopo()` injetam `tenant_id`+`rag_namespace` e recusam divergência.
- **Gate fail-closed de política IA**: Sem política ativa (`politica_ia.ativo == True`), `injetar_contexto` retorna vazio e gravações são bloqueadas.
- **Dreaming assíncrono**: Celery beat diário, não compete com execução de tarefas.
- **State-Aware Supersession por app**: `update` com `_deleted` + `remember` com `superseded_by` (não é nativo no EpochDB).
- **Anonimização LGPD**: Reuso de `observabilidade/compliance.py` para PII antes de gravar memória.

## 4. Perguntas ainda em aberto

Nenhuma. Todas as 3 dúvidas foram resolvidas na sessão de `/reversa-clarify`.
