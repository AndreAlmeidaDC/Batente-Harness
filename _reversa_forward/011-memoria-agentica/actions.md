# Actions: memoria_agentica — Memória Agêntica de Longo Prazo

> Identificador: `011-memoria-agentica`
> Data: `2026-11-17`
> Roadmap: `_reversa_forward/011-memoria-agentica/roadmap.md`

## Resumo

| Métrica | Valor |
|---------|-------|
| Total de ações | 48 |
| Paralelizáveis (`[//]`) | 11 |
| Maior cadeia de dependência | 16 |

## Fase 1, Preparação

<!-- Setup, scaffolding, migrações iniciais, configuração de infraestrutura local. -->

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T001 | Criar app `memoria_agentica/` com estrutura de pastas e registrar em INSTALLED_APPS | - | `[//]` | `memoria_agentica/`, `harness_base_pme/settings/base.py` | 🟢 | `[X]` |
| T002 | Criar modelo `ConfiguracaoMemoria` com CheckConstraint de exatamente um escopo + migration | T001 | - | `memoria_agentica/models.py`, `memoria_agentica/migrations/0001_initial.py` | 🟡 | `[X]` |
| T003 | Criar modelo `MemoriaNota` + migration | T002 | - | `memoria_agentica/models.py`, `memoria_agentica/migrations/0001_initial.py` | 🟡 | `[X]` |
| T004 | Criar modelo `DreamingJob` + migration | T003 | - | `memoria_agentica/models.py`, `memoria_agentica/migrations/0001_initial.py` | 🟡 | `[X]` |
| T005 | Criar modelo `SessaoMemoria` + migration | T004 | - | `memoria_agentica/models.py`, `memoria_agentica/migrations/0001_initial.py` | 🟡 | `[X]` |
| T006 | Implementar `EscopoService.resolver_escopo()` para tenant/dept/agente/usuario | T002 | - | `memoria_agentica/services/escopo.py` | 🟡 | `[X]` |
| T007 | Implementar `EpochAdapter` com mapeamento API EpochDB 1.11.2 (remember, search, propose, timeline) | T006 | - | `memoria_agentica/services/epoch_adapter.py` | 🟢 | `[X]` |
| T008 | Implementar `supersede()` por aplicação (update com `_deleted` + remember com `superseded_by`) | T007 | - | `memoria_agentica/services/epoch_adapter.py` | 🟡 | `[X]` |
| T009 | Implementar fallback `entity_graph()`/`get_entity()` com `query`+`multi_hop` no modo remoto síncrono | T007 | - | `memoria_agentica/services/epoch_adapter.py` | 🟡 | `[X]` |
| T010 | Implementar gate fail-closed de política de IA em `MemoriaService.injetar_contexto` | T007 | - | `memoria_agentica/services/fachada.py` | 🟢 | `[X]` |
| T011 | Implementar backend da Working Memory (`state_data` + cache Django `memoria_working:{sessao_id}`) | T006 | `[//]` | `memoria_agentica/services/working_memory.py` | 🟡 | `[X]` |
| T012 | Implementar `MemoriaService` (fachada) com resolver_escopo + configurar | T006, T007, T011 | - | `memoria_agentica/services/fachada.py` | 🟡 | `[X]` |

## Fase 2, Testes

<!-- Testes que precisam existir antes ou logo após o núcleo. -->

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T013 | Teste de isolamento multi-tenant: tenant A não acessa memória do tenant B | T002 | `[//]` | `memoria_agentica/tests/test_isolamento.py` | 🟢 | `[X]` |
| T014 | Teste de constraint de exatamente um escopo em `ConfiguracaoMemoria` | T002 | `[//]` | `memoria_agentica/tests/test_escopo.py` | 🟢 | `[X]` |
| T015 | Teste unitário de `EpochAdapter.remember`/`search` com scope | T007 | `[//]` | `memoria_agentica/tests/test_epoch_adapter.py` | 🟢 | `[X]` |
| T016 | Teste de gate fail-closed: sem política de IA ⇒ `injetar_contexto` retorna vazio | T010 | `[//]` | `memoria_agentica/tests/test_gate_politica_ia.py` | 🟢 | `[X]` |

## Fase 3, Núcleo

<!-- Lógica central da feature: 4 camadas CoALA. -->

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T017 | Implementar `WorkingMemory.montar_prompt()` com `get_hot_summary_snapshot()` | T011, T012 | - | `memoria_agentica/camadas/working.py` | 🟡 | `[X]` |
| T018 | Implementar `WorkingMemory.compactar()` (extrai excedentes para Episodic) | T017 | - | `memoria_agentica/camadas/working.py` | 🟡 | `[X]` |
| T019 | Implementar `EpisodicMemory.armazenar()` (episódios no cold tier) | T012 | - | `memoria_agentica/camadas/episodic.py` | 🟡 | `[X]` |
| T020 | Implementar `EpisodicMemory.recuperar()` com RRF + temporal neighbors | T019 | - | `memoria_agentica/camadas/episodic.py` | 🟡 | `[X]` |
| T021 | Implementar `SemanticMemory.armazenar_nota()` (nota + KG triples) | T012 | - | `memoria_agentica/camadas/semantic.py` | 🟡 | `[X]` |
| T022 | Implementar `SemanticMemory.recuperar()` com RRF + KG expansion | T021 | - | `memoria_agentica/camadas/semantic.py` | 🟡 | `[X]` |
| T023 | Implementar `SemanticMemory.superseder()` (marca antigo, cria novo) | T022 | - | `memoria_agentica/camadas/semantic.py` | 🟡 | `[X]` |
| T024 | Implementar `SemanticMemory.consolidar()` (merge de notas similares) | T023 | - | `memoria_agentica/camadas/semantic.py` | 🟡 | `[X]` |
| T025 | Implementar `SemanticMemory.expirar()` (marca nota como expirada) | T024 | - | `memoria_agentica/camadas/semantic.py` | 🟡 | `[X]` |
| T026 | Implementar `ProceduralMemory.extrair_de_trajetoria()` (AWM pattern) | T012 | - | `memoria_agentica/camadas/procedural.py` | 🟡 | `[X]` |
| T027 | Implementar `ProceduralMemory.armazenar()` como SKILL atom (`remember_skill`) | T026 | - | `memoria_agentica/camadas/procedural.py` | 🟡 | `[X]` |
| T028 | Implementar `ProceduralMemory.recuperar()` (hot-summary injection como few-shot) | T027 | - | `memoria_agentica/camadas/procedural.py` | 🟡 | `[X]` |
| T029 | Implementar `ProceduralMemory.promover_para_skill()` (promove para skills/ app) | T028 | - | `memoria_agentica/camadas/procedural.py` | 🟡 | `[X]` |

## Fase 4, Integração

<!-- Cola com react_loop, dreaming, compliance, billing. -->

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T030 | Integrar injeção de memória no `react_loop.py` (passo 0: gate política + injetar_contexto) | T017, T021, T028 | - | `agente_runtime/grafo/react_loop_helpers.py` | 🟡 | `[X]` |
| T031 | Implementar captura de correções no chat (👍/👎 + campo de correção) | T021 | - | `interface_no_code/views/chat.py` | 🟡 | `[X]` |
| T032 | Implementar `dreaming_run` Celery task (analisa transcripts, aplica mudanças via `propose()`) | T025, T029, T010 | - | `memoria_agentica/tasks.py` | 🟡 | `[X]` |
| T033 | Implementar prompt de dreaming (template com JSON estruturado de saída) | T032 | - | `memoria_agentica/templates/dreaming_prompt.txt` | 🟡 | `[X]` |
| T034 | Implementar validadores LCAG para dreaming (`propose` com validação contra transcripts) | T032 | - | `memoria_agentica/services/validadores_lcag.py` | 🟡 | `[X]` |
| T035 | Implementar dreaming com revisão humana (PacoteMudancasMemoria) | T034 | - | `memoria_agentica/tasks.py` (integrado) | 🟡 | `[X]` |
| T036 | Agendar `dreaming_run` no Celery beat (diário, 3h) | T032 | - | `harness_base_pme/settings/base.py` | 🟢 | `[X]` |
| T037 | Integrar `limpar_retidos()` para limpeza de memórias expiradas (30 dias notas, 90 dias episódios) | T025 | - | `observabilidade/compliance.py` | 🟡 | `[X]` |
| T038 | Integrar `dreaming_budget_tokens` com `billing_byok` + monitoramento por agente | T032 | - | `memoria_agentica/tasks.py`, `harness_base_pme/settings/base.py` | 🟡 | `[X]` |

## Fase 5, Polimento

<!-- Logs, telemetria, mensagens, documentação curta, benchmarks, UI. -->

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T039 | Implementar benchmark LoCoMo (multi-hop recall, recall@5 ≥ 0.8) | T022 | `[//]` | `memoria_agentica/benchmarks/locomo.py` | 🟡 | `[X]` |
| T040 | Implementar benchmark PersonaMem (preferências evolutivas, accuracy ≥ 0.75) | T022 | `[//]` | `memoria_agentica/benchmarks/personamem.py` | 🟡 | `[X]` |
| T041 | Implementar benchmark LongMemEval-v2 (recall de detalhes, recall@3 ≥ 0.85) | T022 | `[//]` | `memoria_agentica/benchmarks/longmem.py` | 🟡 | `[X]` |
| T042 | Implementar evals de memória no `observabilidade/` (antes/depois de dreaming) | T032 | `[//]` | `observabilidade/evals_memoria.py` | 🟡 | `[X]` |
| T043 | UI de configuração de memória (por tenant/dept/agente/usuário, hierárquico como RAG) | T002 | - | `memoria_agentica/views.py`, `memoria_agentica/urls.py`, `memoria_agentica/templates/memoria_agentica/configuracao.html` | 🟡 | `[X]` |
| T044 | UI de visualização de memórias (notas, procedimentos, representações) | T021, T027 | - | `memoria_agentica/views.py`, `memoria_agentica/templates/memoria_agentica/listar_memorias.html` | 🟡 | `[X]` |
| T045 | UI de revisão de dreaming (aprovar/rejeitar PacoteMudancasMemoria) | T035 | - | `memoria_agentica/views.py`, `memoria_agentica/templates/memoria_agentica/revisar_dreaming.html` | 🟡 | `[X]` |
| T046 | Política de IA: seção "Memória e aprendizado" (tenant controla se agente pode aprender) | T010 | - | `interface_no_code/templates/interface_no_code/politica_ia/canvas.html` | 🟡 | `[X]` |
| T047 | Integração com compliance: `limpar_retidos()` inclui memórias; exportação de memórias (LGPD) | T037 | - | `observabilidade/compliance.py` | 🟡 | `[X]` |
| T048 | Documentação curta (`memoria_agentica/README.md`) e logs de auditoria | T047 | `[//]` | `memoria_agentica/README.md` | 🟢 | `[X]` |

## Notas de execução

<!--
Reservado para /reversa-coding registrar avisos ou observações que surgiram durante a execução.
Não use isso para corrigir ações, edits manuais ficam fora deste arquivo, vão direto no código.
-->

## Histórico de alterações

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-11-17 | Versão inicial gerada por `/reversa-to-do` | reversa |
