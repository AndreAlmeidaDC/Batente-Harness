# Legacy Impact — memoria_agentica (011-memoria-agentica)

> Data: `2026-11-17`
> Feature: `011-memoria-agentica` — Memória Agêntica de Longo Prazo
> Política de edição do legado: `allowLegacyEdits: true`, `allowedPaths: []` (liberação irrestrita)

## Resumo

Esta feature adiciona o app `memoria_agentica/` com 4 camadas CoALA (Working, Episodic, Semantic, Procedural) persistidas em EpochDB 1.11.2 (banco único do RAG, feature 009), com aprendizado via dreaming offline (Celery beat diário). Nenhuma regra de negócio existente do legado foi alterada; todas as mudanças são aditivas.

## Arquivos Afetados

| Arquivo afetado | Componente | Tipo | Severidade | Justificativa |
|-----------------|------------|------|------------|---------------|
| `memoria_agentica/` (app novo) | `memoria_agentica` | `componente-novo` | MEDIUM | App completo com 4 camadas CoALA, EpochAdapter, MemoriaService, DreamingJob |
| `memoria_agentica/models.py` | `memoria_agentica` (modelos) | `componente-novo` | MEDIUM | 4 modelos: `ConfiguracaoMemoria`, `MemoriaNota`, `DreamingJob`, `SessaoMemoria` |
| `memoria_agentica/migrations/0001_initial.py` | `memoria_agentica` (migrations) | `delta-de-dados` | MEDIUM | Migration inicial para os 4 modelos novos |
| `memoria_agentica/services/escopo.py` | `memoria_agentica` (serviços) | `componente-novo` | MEDIUM | `EscopoService.resolver_escopo()` para tenant/dept/agente/usuario |
| `memoria_agentica/services/epoch_adapter.py` | `memoria_agentica` (serviços) | `componente-novo` | MEDIUM | Adaptador EpochDB 1.11.2 (remember, search, propose, supersede, timeline, entity_graph, get_entity) |
| `memoria_agentica/services/working_memory.py` | `memoria_agentica` (serviços) | `componente-novo` | MEDIUM | Working Memory (state_data + cache Django `memoria_working:{sessao_id}`) |
| `memoria_agentica/services/fachada.py` | `memoria_agentica` (serviços) | `componente-novo` | MEDIUM | `MemoriaService` fachada com gate fail-closed de política de IA |
| `memoria_agentica/camadas/working.py` | `memoria_agentica` (camadas) | `componente-novo` | MEDIUM | Working Memory (Camada 1) |
| `memoria_agentica/camadas/episodic.py` | `memoria_agentica` (camadas) | `componente-novo` | MEDIUM | Episodic Memory (Camada 2) |
| `memoria_agentica/camadas/semantic.py` | `memoria_agentica` (camadas) | `componente-novo` | MEDIUM | Semantic Memory (Camada 3) |
| `memoria_agentica/camadas/procedural.py` | `memoria_agentica` (camadas) | `componente-novo` | MEDIUM | Procedural Memory (Camada 4 - SKILL atoms) |
| `memoria_agentica/services/rate_limit.py` | `memoria_agentica` (segurança) | `componente-novo` | MEDIUM | Rate limit por sessão via Redis |
| `memoria_agentica/services/file_lock.py` | `memoria_agentica` (segurança) | `componente-novo` | MEDIUM | Lock exclusivo por caminho (anti-TOCTOU) |
| `memoria_agentica/services/rate_limit.py` | `memoria_agentica` (segurança) | `componente-novo` | MEDIUM | Rate limit por sessão via Redis |
| `memoria_agentica/tasks.py` | `memoria_agentica` (tasks) | `componente-novo` | MEDIUM | Dreaming run Celery task com validadores LCAG |
| `memoria_agentica/admin.py` | `memoria_agentica` (admin) | `componente-novo` | LOW | Admin para os 4 modelos |
| `memoria_agentica/urls.py` | `memoria_agentica` (URLs) | `componente-novo` | LOW | URLs de configuração, listagem, revisão |
| `memoria_agentica/views.py` | `memoria_agentica` (views) | `componente-novo` | LOW | Views de CRUD de raízes, listagem, revisão dreaming |
| `memoria_agentica/templates/memoria_agentica/configuracao.html` | `memoria_agentica` (UI) | `componente-novo` | LOW | Template de configuração de memória |
| `memoria_agentica/templates/memoria_agentica/listar_memorias.html` | `memoria_agentica` (UI) | `componente-novo` | LOW | Template de listagem de memórias |
| `memoria_agentica/templates/memoria_agentica/revisar_dreaming.html` | `memoria_agentica` (UI) | `componente-novo` | LOW | Template de revisão de dreaming |
| `memoria_agentica/README.md` | `memoria_agentica` (docs) | `componente-novo` | LOW | Documentação curta |
| `memoria_agentica/benchmarks/locomo.py` | `memoria_agentica` (benchmarks) | `componente-novo` | MEDIUM | Benchmark LoCoMo (recall@5) |
| `memoria_agentica/benchmarks/personamem.py` | `memoria_agentica` (benchmarks) | `componente-novo` | MEDIUM | Benchmark PersonaMem (accuracy) |
| `memoria_agentica/benchmarks/longmem.py` | `memoria_agentica` (benchmarks) | `componente-novo` | MEDIUM | Benchmark LongMemEval-v2 (recall@3) |
| `observability/evals_memoria.py` | `observabilidade` (evals) | `componente-novo` | MEDIUM | Evals de memória (antes/depois dreaming) |
| `observabilidade/compliance.py` | `observabilidade` (compliance) | `componente-extendido` | MEDIUM | `limpar_quarentena_arquivos()` + limpeza de memórias expiradas |
| `agente_runtime/grafo/react_loop_helpers.py` | `agente_runtime` (grafo) | `componente-extendido` | MEDIUM | Injeção de memória no system prompt (seção 10) |
| `interface_no_code/views/chat.py` | `interface_no_code` (UI) | `componente-extendido` | MEDIUM | Captura de correções do usuário (👍/👎 → MemoriaNota) |
| `harness_base_pme/settings/base.py` | `harness_base_pme` (config) | `componente-extendido` | LOW | `memoria_agentica` no INSTALLED_APPS; dreaming no celery-beat |
| `interface_no_code/templates/interface_no_code/politica_ia/canvas.html` | `interface_no_code` (UI) | `componente-extendido` | LOW | Seção de memória na política de IA |

## Diff Conceitual por Componente

### `memoria_agentica/models.py`
- **Adição**: 4 modelos Django para memória agêntica (`ConfiguracaoMemoria`, `MemoriaNota`, `DreamingJob`, `SessaoMemoria`).
- `ConfiguracaoMemoria` tem CheckConstraint de "exatamente um escopo" (tenant, department, agente ou usuario).

### `memoria_agentica/services/epoch_adapter.py`
- **Adição**: Adaptador EpochDB 1.11.2 com mapeamento para `remember`, `search`, `propose` (two-phase commit), `supersede` (por aplicação), `timeline`, `entity_graph`, `get_entity` (com fallback para `query`+`multi_hop` no remoto síncrono), `get_hot_summary_snapshot`, `remember_skill`, `get_skill`, `list_skills`.

### `memoria_agentica/services/working_memory.py`
- **Adição**: Working Memory residindo em `state_data` + cache Django (`memoria_working:{sessao_id}`, TTL 24h).

### `memoria_agentica/services/fachada.py`
- **Adição**: `MemoriaService` fachada com gate fail-closed de política de IA (verifica `politica_ia.ativo` antes de qualquer operação de memória).

### `memoria_agentica/camadas/`
- **Adição**: 4 camadas CoALA (Working, Episodic, Semantic, Procedural) como módulos independentes.

### `memoria_agentica/tasks.py`
- **Adição**: `dreaming_run` Celery task com validadores LCAG, integração com `billing_byok` para orçamento de tokens, fallback para `entity_graph`/`get_entity` no remoto síncrono.

### `harness_base_pme/settings/base.py`
- **Extensão**: `memoria_agentica` adicionado ao `INSTALLED_APPS`; dreaming agendado no Celery beat (diário, 3h).

### `agente_runtime/grafo/react_loop_helpers.py`
- **Extensão**: Injeção de memória agêntica no system prompt (seção 10), gate fail-closed de política de IA.

### `interface_no_code/views/chat.py`
- **Extensão**: Captura de correções do usuário (👍/👎 → `MemoriaNota` tipo=correcao).

### `observabilidade/compliance.py`
- **Extensão**: `limpar_quarentena_arquivos()` + limpeza de memórias expiradas no `limpar_retidos()`.

### `interface_no_code/templates/interface_no_code/politica_ia/canvas.html`
- **Extensão**: Seção 9 (Memória e aprendizado) adicionada ao canvas da Política de IA.

## Preservadas

Todas as regras 🟢 do `_reversa_sdd/domain.md` continuam intactas:

| Regra | Descrição | Status |
|-------|-----------|--------|
| R001 | Todo dado pertence a um `Tenant` — isolamento físico e lógico obrigatório | 🟢 Intacta |
| R013-R018 | LGPD + PL 2338: anonimização, exportação, retenção, DPIA | 🟢 Intacta |
| D005 | Isolamento app `rag` (não importa `memoria`) preservado | 🟢 Intacta |

## Modificadas

Nenhuma regra 🟢 do `_reversa_sdd/domain.md` foi alterada ou removida. As mudanças são aditivas.

## Regras de Negócio Novas (RF-01 a RF-16)

Consulte `_reversa_forward/011-memoria-agentica/requirements.md`, seção 5, para o catálogo completo das regras de negócio novas introduzidas por esta feature.
