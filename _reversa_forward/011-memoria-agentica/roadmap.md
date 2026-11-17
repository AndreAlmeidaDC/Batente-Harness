# Roadmap: memoria_agentica — Memória Agêntica de Longo Prazo

> Identificador: `011-memoria-agentica`
> Data: `2026-11-17`
> Requirements: `_reversa_forward/011-memoria-agentica/requirements.md`
> Confidência: 🟢 CONFIRMADO, 🟡 INFERIDO, 🔴 LACUNA

## 1. Resumo da abordagem

Implementar o app `memoria_agentica/` com 4 camadas CoALA (Working, Episodic, Semantic, Procedural) persistidas em EpochDB 1.11.2 (banco único do RAG, feature 009). A abordagem segue o princípio D003 ("Código impõe, Prompt sugere"): o LLM propõe a memória, mas a segurança (isolamento por tenant, gate fail-closed de política de IA, anonimização) vive no código. O fluxo principal é: captura de memória durante a sessão → injeção no system prompt → dreaming offline (Celery beat diário) para consolidação. EpochDB é a fonte da verdade; modelos Django são espelhos para auditoria. Dreaming usa `propose()` (two-phase commit nativo com `SymbolicValidator` opt-in). Working Memory reside no `state_data` da `AgentSession` + espelho cache Django (`memoria_working:{sessao_id}`).

## 2. Princípios aplicados

| Princípio | Como a feature se relaciona | Status |
|-----------|------------------------------|--------|
| D003: "Código impõe, Prompt sugere" | Allowlist, gates, aprovação e anonimização vivem em código, não no prompt | respeita |
| A003: `ferramentas` = núcleo compartilhado | Não se aplica diretamente; `memoria_agentica` é app autônomo de memória | respeita (não conflita) |
| R001: Isolamento por tenant | `metadados_escopo()`/`filtros_escopo()` injetam `tenant_id`+`rag_namespace` | respeita |
| R011-R018 (LGPD/PL 2338) | Anonimização, retenção, esquecimento, exportação | respeita |
| D001: Alta coesão | Cada camada (Working/Episodic/Semantic/Procedural) é um módulo independente | respeita |
| D002: Baixo acoplamento | Camadas comunicam via eventos, não se chamam diretamente | respeita |
| D005: Isolamento app `rag` | `memoria_agentica` não importa `memoria/` nem `rag/` diretamente; usa EpochDB via adapter | respeita |

## 3. Decisões técnicas

| ID | Decisão | Justificativa | Alternativas descartadas | Confidência |
|----|---------|----------------|--------------------------|-------------|
| D-01 | EpochDB 1.11.2 como storage único | Já é o banco único do RAG (feature 009); evita duplicação de storage | ChromaDB/pgvector/Neo4j (removidos na feature 009) | 🟢 |
| D-02 | `propose()` para two-phase commit | Nativo no EpochDB com `SymbolicValidator` opt-in; zero overhead sem validators | Implementar validação customizada fora do banco | 🟢 |
| D-03 | `supersede()` por aplicação | EpochDB não tem `supersede()` nativo; usar `update` com `_deleted` + `remember` com `superseded_by` | Delegar ao banco (não existe) | 🟡 |
| D-04 | `entity_graph`/`get_entity` fallback | Não existem no `RemoteEpochDB` síncrono (produção); usar `query`+`multi_hop` | Chamar diretamente e falhar em produção | 🟡 |
| D-05 | Working Memory = `state_data` + cache Django | EpochDB é índice persistente, não adequado para working memory volátil de turno | Armazenar working memory no EpochDB (latência desnecessária) | 🟡 |
| D-06 | `dreaming_budget_tokens` integrado a `billing_byok` | Rastreia e cobra custo real por tenant com monitoramento por agente | Apenas rastreamento interno sem cobrança | 🟡 |
| D-07 | UI integrada à UX existente | Segue escopo hierárquico do RAG (sessão → agente → departamento → empresa) | Página dedicada separada | 🟡 |
| D-08 | Benchmarks CS329Z como banch do projeto | Relatório de referência de qualidade, não teste de CI | Executar em CI como regressão automática | 🟡 |

## 4. Premissas

| Premissa | Origem (`requirements.md` seção) | Risco se errada |
|----------|----------------------------------|-----------------|
| `billing_byok` disponível para rastrear custo de dreaming | Seção 9 (Esclarecimentos, Q1) | Se não houver integração, custo de dreaming não é visível por agente |
| UI existente suporta escopo hierárquico (sessão → agente → dept → empresa) | Seção 9 (Esclarecimentos, Q2) | Se não suportar, UI de configuração precisará ser refeita |
| Benchmarks CS329Z são referência, não regressão de CI | Seção 9 (Esclarecimentos, Q3) | Se forem exigidos em CI, podem gerar falsos positivos de regressão |

## 5. Delta arquitetural

| Componente | Arquivo de origem no legado | Tipo de mudança | Resumo |
|------------|------------------------------|-----------------|--------|
| `agente_runtime/grafo/react_loop.py` | `_reversa_sdd/architecture.md#C4 Componentes — agente_runtime` | contrato-alterado | Integra injeção de memória no system prompt via `MemoriaService.injetar_contexto()` |
| `agente_runtime/grafo/politica_guardrails.py` | `_reversa_sdd/domain.md#Segurança e Aprovação` | componente-extendido | Adiciona `verificar_tool_os_arquivo` (herdado de ferramentas_os) e gate de memória fail-closed |
| `memoria_agentica/` (app novo) | `_reversa_sdd/memoria_agentica/design.md` | componente-novo | 4 camadas CoALA, EpochAdapter, MemoriaService, DreamingJob |
| `observabilidade/compliance.py` | `_reversa_sdd/domain.md#LGPD + PL 2338 Compliance` | componente-extendido | `limpar_quarentena_arquivos` (herdado de ferramentas_os) + limpeza de memórias expiradas |
| `billing_byok/services/vault.py` | `_reversa_sdd/domain.md#Princípios de Design` | componente-extendido | Rastreamento de custo de dreaming por tenant/agente |

## 6. Delta no modelo de dados

- Resumo das mudanças: 4 modelos Django novos (`ConfiguracaoMemoria`, `MemoriaNota`, `DreamingJob`, `SessaoMemoria`) com migrations, isolamento por tenant e CheckConstraint de exatamente um escopo.
- Detalhe completo em: `_reversa_forward/011-memoria-agentica/data-delta.md`

## 7. Delta de contratos externos

| Contrato | Tipo | Arquivo de detalhe |
|----------|------|--------------------|
| Nenhum | n/a | n/a |

Nenhum contrato externo (HTTP, fila, gRPC, GraphQL, arquivo) é afetado — todas as operações são internas ao Django/EpochDB.

## 8. Plano de migração

1. Criar migrations para `ConfiguracaoMemoria`, `MemoriaNota`, `DreamingJob`, `SessaoMemoria`
2. Executar `makemigrations --check --dry-run` para validar limpeza
3. Aplicar migrations no banco de desenvolvimento e produção
4. Nenhuma migration de dados necessária (tabelas novas, sem dados existentes)

## 9. Riscos e mitigações

| Risco | Impacto | Probabilidade | Mitigação |
|-------|---------|---------------|-----------|
| Memory poisoning (nota falsa persiste) | alto | médio | Dreaming verifica contra transcripts; `propose()` com `SymbolicValidator`; confiança por nota (≥0.3 leitura, ≥0.8 promoção) |
| Context overflow (muitas notas no prompt) | médio | médio | RRF top-k; compactação existente; `get_hot_summary_snapshot()` limita a 5+5 no prompt |
| Supersession incorreta (fato válido sobrescrito) | médio | médio | `supersede()` não é nativo — implementar por app (`update` com `_deleted` + `remember` com `superseded_by`) |
| Escopo incorreto (vazamento entre tenants) | alto | baixo | `metadados_escopo()` / `filtros_escopo()` recusam divergência (ValueError); testes de isolamento |
| `entity_graph()`/`get_entity()` indisponíveis no remoto | médio | médio | Evitar em caminhos críticos; usar `query`+`multi_hop` como fallback |
| Sem paginação nativa no EpochDB | médio | médio | Paginar por aplicação com `created_at` como cursor; teto 10.000 itens |
| Dreaming custoso (tokens) | médio | médio | `dreaming_budget_tokens` integrado a `billing_byok`; job aborta se orçamento esgotado |

## 10. Critério de pronto

- [ ] Todas as ações do `actions.md` marcadas `[X]`
- [ ] `cross-check.md` (se executado) sem CRITICAL nem HIGH
- [ ] `regression-watch.md` gerado
- [ ] Re-extração reversa executada e sem regressão vermelha (recomendado, não obrigatório)

## 11. Histórico de alterações

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-11-17 | Versão inicial gerada por `/reversa-plan` | reversa |
