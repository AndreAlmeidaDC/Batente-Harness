# Requirements: memoria_agentica — Memória Agêntica de Longo Prazo

> Identificador: `011-memoria-agentica`
> Data: `2026-11-17`
> Pasta da extração reversa: `_reversa_sdd/`
> Confidência: 🟢 CONFIRMADO, 🟡 INFERIDO, 🔴 LACUNA / DÚVIDA

## 1. Resumo executivo

App `memoria_agentica/` de memória de longo prazo para agentes multi-sessão. Implementa 4 camadas (CoALA: Working, Episodic, Semantic, Procedural) persistidas em EpochDB 1.11.2 (banco único do RAG, feature 009), com aprendizado via dreaming (processo offline, Celery beat diário). Gate fail-closed de política de IA: sem política ativa, memória é desabilitada.

## 2. Contexto a partir do legado

| Fonte | Trecho relevante | Confidência |
|-------|------------------|-------------|
| `_reversa_sdd/architecture.md#C4 Componentes — agente_runtime` | `agente_runtime` é execução (grafo, models, tasks) — não contém UI | 🟢 |
| `_reversa_sdd/domain.md#Multi-Tenancy Rigoroso` | R001: Todo dado pertence a um `Tenant` — isolamento físico e lógico obrigatório | 🟢 |
| `_reversa_sdd/domain.md#LGPD + PL 2338 Compliance` | R013-R018: anonimização, exportação, retenção, DPIA | 🟢 |
| `_reversa_sdd/inventory.md#Tecnologias` | EpochDB 1.11.2 é o banco RAG + memória (feature 009) | 🟢 |
| `_reversa_sdd/inventory.md#Áreas de foco` | Memória: `memoria/`, `rag/` (EpochDB), `contexto/` | 🟢 |
| `_reversa_sdd/memoria_agentica/requirements.md#Visão Geral` | 4 camadas CoALA, EpochDB storage único, dreaming offline | 🟢 |
| `_reversa_sdd/memoria_agentica/design.md#Interface — EpochAdapter` | Mapeamento contra API real do EpochDB 1.11.2 validado | 🟢 |
| `_reversa_sdd/memoria_agentica/design.md#Fluxo 1` | Gate fail-closed de política de IA (passo 0) | 🟢 |

## 3. Personas e cenários de uso

| Persona | Objetivo | Cenário-chave |
|---------|----------|---------------|
| Agente de IA | Reter conhecimento entre sessões (fatos, preferências, erros, procedimentos) | Na próxima sessão, recuperar notas de alta confiança injetadas no system prompt |
| Supervisor do tenant | Configurar camadas de memória por escopo | Habilitar/desabilitar Working, Episodic, Semantic, Procedural por tenant/dept/agente/usuário |
| Usuário final | Corrigir preferências do agente | Enviar feedback 👎 com correção; agente lembra na próxima sessão |
| Admin de compliance | Garantir retenção e esquecimento | Limpar memórias expiradas; exportar memórias do usuário (LGPD) |

## 4. Regras de negócio novas ou alteradas

1. **RN-01:** Memória é escopada por tenant (isolamento obrigatório) 🟢
   - Origem no legado: `_reversa_sdd/domain.md#R001`
   - Tipo: nova
2. **RN-02:** Cada camada é um módulo independente (comunicação via eventos) 🟡
   - Origem no legado: `_reversa_sdd/memoria_agentica/requirements.md#Regras de Negócio`
   - Tipo: nova
3. **RN-03:** Dreaming roda assíncrono (Celery beat, diário) e não compete com execução de tarefas 🟡
   - Origem no legado: `_reversa_sdd/memoria_agentica/requirements.md#Regras de Negócio`
   - Tipo: nova
4. **RN-04:** Notas de memória têm confiança (0.0-1.0) e podem ser verificadas contra transcripts 🟡
   - Origem no legado: `_reversa_sdd/memoria_agentica/requirements.md#Regras de Negócio`
   - Tipo: nova
5. **RN-05:** Memória de usuário requer opt-in explícito (privacidade) 🟡
   - Origem no legado: `_reversa_sdd/memoria_agentica/requirements.md#Regras de Negócio`
   - Tipo: nova
6. **RN-06:** Sem política de IA ativa ⇒ memória desabilitada (fail-closed) 🟢
   - Origem no legado: `_reversa_sdd/memoria_agentica/requirements.md#Regras de Negócio`
   - Tipo: nova
7. **RN-07:** Dreaming com revisão humana é configurável por tenant 🟡
   - Origem no legado: `_reversa_sdd/memoria_agentica/requirements.md#Regras de Negócio`
   - Tipo: nova
8. **RN-08:** ConfiguracaoMemoria exige exatamente um escopo preenchido (CheckConstraint + clean()) 🟢
   - Origem no legado: `_reversa_sdd/memoria_agentica/design.md#ConfiguracaoMemoria`
   - Tipo: nova
9. **RN-09:** EpochDB é fonte da verdade; modelos Django são espelhos para auditoria 🟢
   - Origem no legado: `_reversa_sdd/memoria_agentica/design.md#Estratégia de sincronização EpochDB ↔ Django`
   - Tipo: nova
10. **RN-10:** `supersede()` não é nativo no EpochDB — implementar por aplicação (_deleted_ + novo `remember`) 🟡
    - Origem no legado: `_reversa_sdd/memoria_agentica/design.md#EpochAdapter`
    - Tipo: nova
11. **RN-11:** `entity_graph()`/`get_entity()` indisponíveis no `RemoteEpochDB` síncrono (produção) — usar `query`+`multi_hop` como fallback 🟡
    - Origem no legado: `_reversa_sdd/memoria_agentica/design.md#EpochAdapter`
    - Tipo: nova
12. **RN-12:** Não há paginação nativa no EpochDB (teto 10.000 itens); paginar por aplicação com `created_at` como cursor 🟡
    - Origem no legado: `_reversa_sdd/memoria_agentica/design.md#Estratégia de sincronização EpochDB ↔ Django`
    - Tipo: nova

## 5. Requisitos Funcionais

| ID | Requisito | Prioridade | Critério de aceite | Confidência |
|----|-----------|------------|--------------------|-------------|
| RF-01 | Implementar 4 camadas de memória (Working, Episodic, Semantic, Procedural) | Must | Cada camada é um módulo independente com interface clara | 🟢 |
| RF-02 | Persistir memórias em EpochDB (tiered HNSW + KG + BM25) | Must | Memórias gravadas no EpochDB com scope por tenant | 🟢 |
| RF-03 | Escopo configurável por tenant/departamento/agente/usuário | Must | ConfiguracaoMemoria permite habilitar/desabilitar camadas por nível; banco exige exatamente um escopo preenchido (CheckConstraint + clean()) | 🟢 |
| RF-04 | Injetar memórias de alta confiança no system prompt (Working Memory) | Must | Notas ≥ 0.3 confiança aparecem no prompt de toda sessão via `get_hot_summary_snapshot()` | 🟢 |
| RF-05 | Dreaming: processo offline de consolidação (corrigir, criar, consolidar, promover, expirar) | Must | Celery task roda diariamente, analisa transcripts, aplica mudanças via `EpochDB.propose()` e `EpochAdapter` | 🟡 |
| RF-06 | Learning loop: registrar falha → teorizar → testar → transformar em regra | Should | Erros de tools geram MemoriaNota; correções do usuário geram notas | 🟡 |
| RF-07 | Extração de procedimentos de trajetórias bem-sucedidas (AWM pattern) | Should | Workflows extraídos e armazenados como SKILL atoms via `remember_skill()` | 🟡 |
| RF-08 | State-Aware Supersession: resolver conflitos de fatos automaticamente | Should | Fato antigo marcado como superseded quando novo é criado (implementado por aplicação) | 🟡 |
| RF-09 | Dreaming com revisão humana (opcional) | Should | Mudanças propostas, não aplicadas, até aprovação do usuário | 🟡 |
| RF-10 | Feedback explícito (👍/👎) no chat | Should | Botões no chat; 👎 abre campo de correção | 🟡 |
| RF-11 | Anonimização de dados sensíveis antes de gravar memória | Must | Padrões de PII detectados e anonimizados (reuso de `observabilidade/compliance.py`) | 🟢 |
| RF-12 | Retenção e expiração de memórias (configurável por camada) | Must | Celery beat limpa memórias expiradas | 🟡 |
| RF-13 | Isolamento multi-tenant: memória de tenant A não acessível por tenant B | Must | Testes de isolamento passam | 🟢 |
| RF-14 | Exportação de memórias do usuário (portabilidade LGPD) | Could | Endpoint JSON para exportar memórias do usuário | 🟡 |
| RF-15 | Gate fail-closed de política de IA | Must | Sem política ativa (`politica_ia.ativo == True`) ⇒ `injetar_contexto` retorna vazio e gravações são bloqueadas; integrado a `agente_runtime/grafo/politica_guardrails.py` | 🟢 |
| RF-16 | Backend da Working Memory | Must | Working Memory reside no `state_data` da `AgentSession` + espelho no cache Django (`memoria_working:{sessao_id}`, TTL 24h); isolamento por sessão → tenant | 🟡 |

## 6. Requisitos Não Funcionais

| Tipo | Requisito | Evidência ou justificativa | Confidência |
|------|-----------|----------------------------|-------------|
| Performance | Busca de memórias < 50ms (hot tier) | EpochDB L1 HNSW: 0.2-0.4ms (medido na biblioteca 1.11.2) | 🟢 |
| Performance | Dreaming < 5min por tenant | `dreaming_budget_tokens` por tenant, integrado a `billing_byok` para rastrear custo; job aborta se orçamento esgotado | 🟡 |
| Performance | Listagem sem paginação nativa | Teto 10.000 itens por chamada (`LIMITE_LISTAGEM`); paginar por aplicação com `created_at` como cursor acima disso | 🟡 |
| Segurança | Memória escopada por tenant (isolamento) | EpochDB scope + `metadados_escopo()`/`filtros_escopo()` injetam `tenant_id`+`rag_namespace` e recusam divergência (ValueError) | 🟢 |
| Segurança | Sem política de IA ativa ⇒ memória desabilitada | `politica_guardrails.py` (fail-closed) | 🟢 |
| Segurança | `entity_graph()`/`get_entity()` não disponíveis no remoto síncrono | Fallback para `query`+`multi_hop` em produção (`RemoteEpochDB`) | 🟡 |
| Compliance | Retenção configurável por camada | `ConfiguracaoMemoria.retencao_*_dias` | 🟡 |
| Compliance | Direito ao esquecimento (apagar todas as camadas) | `limpar_retidos()` estendido para memórias | 🟡 |
| Observabilidade | DreamingJob registrado (status, métricas) | `DreamingJob` model | 🟡 |

## 7. Critérios de Aceitação

```gherkin
Cenário: Injeção de memória no system prompt
  Dado um agente com memória habilitada e política de IA ativa
  Quando uma sessão é iniciada
  Então `injetar_contexto` retorna string com notas de confiança ≥ 0.3
  E a string é injetada no system prompt via `get_hot_summary_snapshot()`

Cenário: Sem política de IA ativa ⇒ memória bloqueada (fail-closed)
  Dado um tenant sem política de IA ativa
  Quando o agente tenta injetar ou gravar memória
  Então a operação é bloqueada e nenhum dado é lido ou gravado na memória

Cenário: Captura de correção do usuário
  Dado uma sessão com memória habilitada
  Quando o usuário envia correção "inclua coluna de desconto"
  Então uma MemoriaNota (tipo=correcao, confiança=0.7) é criada na Camada 3
  E na próxima sessão, a nota aparece no system prompt

Cenário: Isolamento multi-tenant
  Dado um tenant A e tenant B com memórias distintas
  Quando o agente do tenant A busca memórias
  Então apenas memórias do tenant A são retornadas

Cenário: Exatamente um escopo em ConfiguracaoMemoria
  Dado uma ConfiguracaoMemoria com mais de um escopo preenchido
  Quando tenta salvar no banco
  Então o banco rejeita com violação de CheckConstraint (exatamente_um_escopo_memoria)

Cenário: Dreaming com correção validada
  Dado um dreaming job concluído
  Quando uma nota tem confiança ≥ 0.8 e está verificada
  Então a nota é promovida para injeção no system prompt via `propose()`
```

## 8. Prioridade MoSCoW

| Item | MoSCoW | Justificativa |
|------|--------|---------------|
| RF-01 a RF-04 (4 camadas + injeção) | Must | Core da arquitetura CoALA |
| RF-02 (EpochDB storage único) | Must | Reusa banco único do RAG (feature 009) |
| RF-03 (escopo configurável + exatamente um) | Must | Isolamento multi-tenant |
| RF-05 (dreaming offline) | Must | Consolidação e correção de memórias |
| RF-11 (anonimização) | Must | Compliance LGPD |
| RF-13 (isolamento multi-tenant) | Must | Segurança |
| RF-15 (gate fail-closed política IA) | Must | Segurança — sem política, nada de memória |
| RF-16 (Working Memory backend) | Must | Precisa de local definido para memória volátil de turno |
| RF-06 a RF-10 (learning loop, AWM, supersession, revisão humana, feedback) | Should | Melhora autonomia ao longo do tempo |
| RF-12 (retenção/expiração) | Should | Compliance LGPD |
| RF-14 (exportação) | Could | Portabilidade (LGPD) |

## 9. Esclarecimentos

### Sessão 2026-11-17

- **Q:** `dreaming_budget_tokens` — integrado a `billing_byok` ou apenas rastreamento interno?
  **R:** Ambos (A + b). Integrado a `billing_byok` para rastrear e cobrar custo real por tenant, **com monitoramento por agente** para saber a granularidade do custo. O `dreaming_budget_tokens` funciona como limite interno por tenant e também como dimensão de agregação por agente dentro do tenant.

- **Q:** UI de configuração de memória — página dedicada ou integrada?
  **R:** Integrada à UI e UX existente, com divisões por nível (do agente até o tenant), seguindo a mesma abordagem de escopo hierárquico já usada no RAG (`escopo_epochdb.py` — sessão → agente → departamento → empresa). Não é uma página dedicada separada.

- **Q:** Benchmarks CS329Z (LoCoMo, PersonaMem, LongMemEval) — CI ou homologação?
  **R:** Aplicado e montado como um **relatório de benchmark do projeto** (banch). Os benchmarks são executados e documentados como referência de qualidade de memória, servindo como base para apresentação e rastreamento de regressão ao longo do tempo.

## 10. Lacunas

> Nenhuma lacuna pendente. Todas as dúvidas da sessão de esclarecimento foram resolvidas.

## 11. Histórico de alterações

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-11-17 | Versão inicial gerada por `/reversa-requirements` ancorada em `_reversa_sdd/memoria_agentica/` (blindado) | reversa |
| 2026-11-17 | Resolução de 3 dúvidas via `/reversa-clarify` (dreaming_budget → billing_byok + monitoramento por agente; UI → integrada UX hierárquica como RAG; benchmarks → relatório banch do projeto) | reversa |

