# Actions — Feature 007: Orchestration + Agentes

> 52 actions atômicas organizadas por fase.
> Cada action tem: ID, descrição, arquivo-alvo, tipo, estimativa.

---

## Fase 1: Fundação (T001-T010)

### T001 — Migration `requirement_text`
- **Arquivo:** `agente_runtime/migrations/00XX_requirement_gate.py`
- **Tipo:** migration
- **Estimativa:** 0.5h
- **Descrição:** Adicionar campo `requirement_text = TextField(blank=True)` em `AgentTemplate.gates_config` via migration de dados (JSONField patch)
- **Verificação:** `python manage.py migrate` sem erro

### T002 — Validação no nó `_gate()`
- **Arquivo:** `agente_runtime/grafo/react_loop.py`
- **Tipo:** código
- **Estimativa:** 2h
- **Descrição:** Em `_gate()`, verificar `gates_config.get("requirement")`. Se existir, validar `AgentState["messages"]` contra as regras. Se violado: `StepOutcome(error="Requirement violado: {descrição}")`
- **Dependência:** T001
- **Verificação:** Teste com requirement que viola → erro; sem requirement → fluxo normal

### T003 — Template 4 cards PT-BR
- **Arquivo:** `interface_no_code/data/requirement_templates.json`
- **Tipo:** conteúdo
- **Estimativa:** 0.5h
- **Descrição:** JSON com 4 templates: `{ "condicoes": ["fale em português", "tom profissional", "não invente dados", "confirme antes de ações destrutivas"], "acao_se_violar": "avisar_e_parar" }`
- **Verificação:** Arquivo válido, legível

### T004 — Toggle "Regras" no Wizard
- **Arquivo:** `interface_no_code/views_designer.py`
- **Tipo:** UI
- **Estimativa:** 2h
- **Descrição:** Na etapa de configuração do blueprint, toggle "Adicionar regras de comportamento". Se ativo, exibe textarea com auto-complete dos 4 templates. Preview: "O agente vai seguir estas regras: ..."
- **Dependência:** T003
- **Verificação:** Toggle aparece, templates são listados, preview funciona

### T005 — Log `requirement_violations`
- **Arquivo:** `agente_runtime/models.py`
- **Tipo:** migration+código
- **Estimativa:** 1h
- **Descrição:** Adicionar `requirement_violations = PositiveIntegerField(default=0)` em `AgentSession`. Em `_gate()`, incrementar quando violação ocorre. Log em `SecurityEvent`.
- **Dependência:** T002
- **Verificação:** Violação incrementa contador; `SecurityEvent` registrado

### T006 — Criar `billing_byok/services/cache.py`
- **Arquivo:** `billing_byok/services/cache.py` (novo)
- **Tipo:** módulo
- **Estimativa:** 3h
- **Descrição:** Classe `LLMCache`: `get(chave)`, `set(chave, valor, ttl)`, `flush(tenant_id)`, `stats(tenant_id)`. Redis backend com `django_redis`. Chave: `llc:{tenant_id}:{sha256}`.
- **Verificação:** Cache hit retorna valor; miss retorna None; flush limpa

### T007 — Integrar cache em `RoteadorLLM.chamar()`
- **Arquivo:** `billing_byok/services/roteador.py`
- **Tipo:** código
- **Estimativa:** 2h
- **Descrição:** Antes de chamar API, `cache.get(hash)`. Se hit: retorna + log `cache_hit=True`. Se miss: chama API + `cache.set()`. Metric em `CustoRecurso`.
- **Dependência:** T006
- **Verificação:** Query repetida → hit; query nova → miss; métricas registradas

### T008 — Toggle `llm_cache_enabled` em Tenant
- **Arquivo:** `multi_tenant/models.py`
- **Tipo:** migration
- **Estimativa:** 0.5h
- **Descrição:** Adicionar `llm_cache_enabled = BooleanField(default=True)` em `Tenant`. Se False: bypass cache.
- **Verificação:** Toggle funciona; False → bypass

### T009 — Dashboard "Tokens economizados"
- **Arquivo:** `interface_no_code/views_dashboard.py`
- **Tipo:** UI
- **Estimativa:** 2h
- **Descrição:** Query `CustoRecurso.objects.filter(cache_hit=True).aggregate(Sum('tokens_economizados'))`. Exibir: "Tokens economizados hoje: X (R$ Y)" + gráfico 7 dias.
- **Dependência:** T008
- **Verificação:** Dashboard exibe valores corretos

### T010 — Testes Fase 1
- **Arquivo:** `agente_runtime/tests/test_requirement_agent.py` (novo)
- **Tipo:** teste
- **Estimativa:** 3h
- **Descrição:** 20 testes: requirement válido, inválido, vazio, múltiplas regras, cache hit, cache miss, cache flush, toggle tenant, violação log, contador
- **Dependência:** T002,T005,T007,T008
- **Verificação:** `pytest` passa 20/20

---

## Fase 2: Multi-Agente (T011-T021)

### T011 — Modelo `AgentWorkflow`
- **Arquivo:** `agente_runtime/models.py`
- **Tipo:** model+migration
- **Estimativa:** 1h
- **Descrição:** Modelo `AgentWorkflow`: nome, descricao, is_active, created_by (FK Employee), versao. Migration auto.
- **Verificação:** `makemigrations` + `migrate` OK

### T012 — Modelo `WorkflowAgent`
- **Arquivo:** `agente_runtime/models.py`
- **Tipo:** model+migration
- **Estimativa:** 1h
- **Descrição:** Modelo `WorkflowAgent`: workflow (FK), template (FK), ordem, papel, config (JSONField). Migration auto.
- **Dependência:** T011
- **Verificação:** Criação via admin OK

### T013 — FK `parent` em `AgentSession`
- **Arquivo:** `agente_runtime/models.py`
- **Tipo:** migration
- **Estimativa:** 0.5h
- **Descrição:** `parent = ForeignKey('self', null=True, on_delete=CASCADE)`. Migration auto.
- **Verificação:** Sub-sessão com parent funciona

### T014 — Criar `HandoffTool`
- **Arquivo:** `ferramentas/tools/handoff_tool.py` (novo)
- **Tipo:** tool
- **Estimativa:** 2h
- **Descrição:** Ferramenta ToolBus `handoff(destino, mensagem, contexto)`. Cria sub-sessão, executa agente destino, retorna resultado. Registro em `ToolBus._registry`.
- **Dependência:** T013
- **Verificação:** Handoff cria sub-sessão; resultado retornado

### T015 — Criar `runtime_multi_agent.py`
- **Arquivo:** `agente_runtime/runtime_multi_agent.py` (novo)
- **Tipo:** módulo
- **Estimativa:** 4h
- **Descrição:** `RuntimeMultiAgent`: recebe `AgentWorkflow`, executa agents em `ordem`. Estado compartilhado `WorkflowState`. Rollback: se falha, para e retorna erro.
- **Dependência:** T012,T014
- **Verificação:** Workflow de 3 agentes executa sequencialmente

### T016 — WorkflowWizard etapa 1
- **Arquivo:** `interface_no_code/views_wizard_workflow.py` (novo)
- **Tipo:** UI
- **Estimativa:** 3h
- **Descrição:** Selecionar agentes do catálogo existente. Lista com checkbox. Mínimo 2, máximo 10.
- **Dependência:** T011
- **Verificação:** Seleção funciona; limites respeitados

### T017 — WorkflowWizard etapa 2
- **Arquivo:** `interface_no_code/views_wizard_workflow.py`
- **Tipo:** UI
- **Estimativa:** 2h
- **Descrição:** Definir ordem (drag-and-drop) e papel de cada agente. Ex: "pesquisador", "redator", "revisor".
- **Dependência:** T016
- **Verificação:** Ordem salva; papel definido

### T018 — WorkflowWizard etapa 3
- **Arquivo:** `interface_no_code/views_wizard_workflow.py`
- **Tipo:** UI
- **Estimativa:** 2h
- **Descrição:** Testar com mock. Input "Olá" → cada agente gera resposta simulada → resultado final.
- **Dependência:** T017
- **Verificação:** Mock executa; resultado exibido

### T019 — WorkflowWizard etapa 4
- **Arquivo:** `interface_no_code/views_wizard_workflow.py`
- **Tipo:** UI
- **Estimativa:** 1h
- **Descrição:** Publicar workflow. Salva `AgentWorkflow` + `WorkflowAgent`. Toggle `is_active`.
- **Dependência:** T018
- **Verificação:** Workflow criado; agentes vinculados

### T020 — Trace sub-sessões
- **Arquivo:** `interface_no_code/templates/agente_session_detail.html`
- **Tipo:** UI
- **Estimativa:** 2h
- **Descrição:** Em `AgentSessionDetailView`, exibir sub-sessões com indentação. Clique expande steps da sub-sessão.
- **Dependência:** T013
- **Verificação:** Sub-sessões aparecem; expand funciona

### T021 — Testes Fase 2
- **Arquivo:** `agente_runtime/tests/test_multi_agent.py` (novo)
- **Tipo:** teste
- **Estimativa:** 3h
- **Descrição:** 15 testes: criação workflow, handoff, execução sequencial, falha, rollback, sub-sessão, trace
- **Dependência:** T015
- **Verificação:** `pytest` passa 15/15

---

## Fase 3: YAML + Builder (T022-T031)

### T022 — Schema YAML
- **Arquivo:** `agente_runtime/workflow_schema.json` (novo)
- **Tipo:** schema
- **Estimativa:** 2h
- **Descrição:** JSON Schema para YAML de workflows: versao, nome, entrypoint, passos (com tipos llm/tool/condition/approval/gate/end). Validação com `jsonschema`.
- **Verificação:** YAML válido passa; inválido falha com mensagem clara

### T023 — Criar `workflow_engine.py`
- **Arquivo:** `agente_runtime/workflow_engine.py` (novo)
- **Tipo:** módulo
- **Estimativa:** 5h
- **Descrição:** `WorkflowEngine.parse(yaml_str)`. Cada step vira nó no `StateGraph`. Tipos: llm → `ChatAgentNode`, tool → `ToolNode`, condition → `ConditionalEdge`, approval → `InterruptNode`, gate → `GateNode`, end → `END`.
- **Dependência:** T022
- **Verificação:** YAML → StateGraph compilado; execução retorna resultado

### T024 — Interpolação `{{state.var}}`
- **Arquivo:** `agente_runtime/workflow_engine.py`
- **Tipo:** engine
- **Estimativa:** 2h
- **Descrição:** Regex `\{\{(.+?)\}\}` em prompts e args. Busca valor em `state`. Se não existe: erro com variáveis disponíveis.
- **Dependência:** T023
- **Verificação:** `{{tema}}` → valor do state; `{{inexistente}}` → erro claro

### T025 — Suporte `sub-workflow`
- **Arquivo:** `agente_runtime/workflow_engine.py`
- **Tipo:** engine
- **Estimativa:** 2h
- **Descrição:** Step `tipo: workflow` com `arquivo: "outra.yaml"`. Engine carrega e injeta como sub-graph.
- **Dependência:** T023
- **Verificação:** Sub-workflow executado inline

### T026 — Editor YAML no Wizard
- **Arquivo:** `interface_no_code/templates/wizard_workflow_yaml.html` (novo)
- **Tipo:** UI
- **Estimativa:** 3h
- **Descrição:** Textarea com CodeMirror (syntax YAML). Validação em tempo real. Erros exibidos inline.
- **Dependência:** T022
- **Verificação:** YAML válido = sem erros; inválido = destaque vermelho

### T027 — Builder visual
- **Arquivo:** `interface_no_code/templates/wizard_workflow_visual.html` (novo)
- **Tipo:** UI
- **Estimativa:** 5h
- **Descrição:** Cards representando steps. Seta连接ando. Drag-and-drop para reordenar. Adicionar step: botão + modal de tipo.
- **Dependência:** T023
- **Verificação:** Cards criados; setas conectam; drag funciona

### T028 — Sync visual ↔ YAML
- **Arquivos:** `wizard_workflow_yaml.html`, `wizard_workflow_visual.html`
- **Tipo:** UI
- **Estimativa:** 3h
- **Descrição:** Alteração no visual → atualiza YAML. Alteração no YAML → atualiza visual. Bidirecional via JS.
- **Dependência:** T026,T027
- **Verificação:** Mudança em um modo reflete no outro

### T029 — Import YAML existente
- **Arquivo:** `interface_no_code/views_wizard_workflow.py`
- **Tipo:** feature
- **Estimativa:** 1h
- **Descrição:** Botão "Importar YAML". Upload → parse → exibe no builder.
- **Dependência:** T023
- **Verificação:** YAML importado → steps exibidos

### T030 — Export workflow como YAML
- **Arquivo:** `interface_no_code/views_wizard_workflow.py`
- **Tipo:** feature
- **Estimativa:** 1h
- **Descrição:** Botão "Exportar YAML". Gera YAML a partir do builder visual.
- **Dependência:** T023
- **Verificação:** Export gera YAML válido

### T031 — Testes Fase 3
- **Arquivo:** `agente_runtime/tests/test_workflow_engine.py` (novo)
- **Tipo:** teste
- **Estimativa:** 3h
- **Descrição:** 15 testes: parse YAML, tipos de step, interpolação, sub-workflow, YAML inválido, sync, import/export
- **Dependência:** T023
- **Verificação:** `pytest` passa 15/15

---

## Fase 4: Streaming SSE (T032-T040)

### T032 — Endpoint `stream_chat`
- **Arquivo:** `interface_no_code/views_chat_teste.py`
- **Tipo:** view
- **Estimativa:** 3h
- **Descrição:** `@require_POST` → `StreamingHttpResponse(mimetype='text/event-stream')`. Header `Cache-Control: no-cache`.
- **Verificação:** POST retorna 200 com `text/event-stream`

### T033 — Thread + Queue
- **Arquivo:** `interface_no_code/streaming.py` (novo)
- **Tipo:** código
- **Estimativa:** 2h
- **Descrição:** `threading.Thread(target=_producer, args=(queue, session, msg))`. Queue com eventos. Consumer itera e gera SSE.
- **Dependência:** T032
- **Verificação:** Thread produz eventos; consumer consome

### T034 — Integrar `graph.astream_events`
- **Arquivo:** `interface_no_code/streaming.py`
- **Tipo:** código
- **Estimativa:** 3h
- **Descrição:** No producer: `async for event in graph.astream_events(...)`. Traduzir para formato SSE: `{tipo: "token", conteudo: "..."}`.
- **Dependência:** T033
- **Verificação:** Tokens aparecem em tempo real

### T035 — JS EventSource
- **Arquivo:** `interface_no_code/static/js/stream_chat.js` (novo)
- **Tipo:** JS
- **Estimativa:** 3h
- **Descrição:** `const es = new EventSource('/sessao/{id}/stream/', {method: 'POST', body: ...})`. Fallback: `fetch()` + reader.
- **Dependência:** T032
- **Verificação:** Chat recebe tokens em tempo real

### T036 — Indicador "digitando"
- **Arquivo:** `interface_no_code/static/css/streaming.css` (novo)
- **Tipo:** CSS
- **Estimativa:** 1h
- **Descrição:** 3 dots pulsantes. Classe `.typing-indicator`. Desaparece com classe `.streaming-active`.
- **Dependência:** T035
- **Verificação:** Aparece antes do primeiro token; desaparece depois

### T037 — Rate limiting
- **Arquivo:** `interface_no_code/middleware.py`
- **Tipo:** middleware
- **Estimativa:** 1h
- **Descrição:** Contador por tenant. Se > 5 streams simultâneos: 429 Too Many Requests.
- **Dependência:** T032
- **Verificação:** 6º stream retorna 429

### T038 — Timeout + cleanup
- **Arquivo:** `interface_no_code/streaming.py`
- **Tipo:** código
- **Estimativa:** 1h
- **Descrição:** `queue.get(timeout=300)` → `done`. Thread join. Cleanup de recursos.
- **Dependência:** T033
- **Verificação:** Após 300s, stream fecha graciosamente

### T039 — Fallback IE11
- **Arquivo:** `interface_no_code/static/js/stream_chat.js`
- **Tipo:** JS
- **Estimativa:** 1h
- **Descrição:** `if (!window.EventSource) { fetch(...).then(r => r.json()).then(data => location.reload()) }`
- **Dependência:** T035
- **Verificação:** IE11: POST normal + reload

### T040 — Testes Fase 4
- **Arquivo:** `interface_no_code/tests/test_streaming.py` (novo)
- **Tipo:** teste
- **Estimativa:** 2h
- **Descrição:** 10 testes: stream abre, eventos chegam, timeout, rate limit, fallback, cleanup
- **Dependência:** T034
- **Verificação:** `pytest` passa 10/10

---

## Fase 5: Catálogo + Polish (T041-T052)

### T041 — Modelo `AgentCatalogEntry`
- **Arquivo:** `skills/models.py`
- **Tipo:** model+migration
- **Estimativa:** 1h
- **Descrição:** Modelo com nome, descricao, nivel, tags, template (FK), autor (FK), downloads, rating.
- **Verificação:** Migration OK

### T042 — Modelo `CatalogCategory`
- **Arquivo:** `skills/models.py`
- **Tipo:** model+migration
- **Estimativa:** 0.5h
- **Descrição:** Modelo com nome, slug, descricao, icone.
- **Dependência:** T041
- **Verificação:** Migration OK

### T043 — API JSON (import/export)
- **Arquivo:** `skills/views_catalog.py` (novo)
- **Tipo:** API
- **Estimativa:** 3h
- **Descrição:** `GET /api/catalog/` (list), `POST /api/catalog/import/` (import), `GET /api/catalog/<id>/export/` (export). JSON schema para validação.
- **Dependência:** T041
- **Verificação:** Import/export round-trip OK

### T044 — Permissões
- **Arquivo:** `skills/views_catalog.py`
- **Tipo:** lógica
- **Estimativa:** 1h
- **Descrição:** Filtro por `nivel`: public (todos), enterprise (mesmo tenant), department (mesmo dept), private (só autor).
- **Dependência:** T041
- **Verificação:** Usuário só vê agentes que tem permissão

### T045 — Busca full-text
- **Arquivo:** `skills/views_catalog.py`
- **Tipo:** search
- **Estimativa:** 1h
- **Descrição:** `Q(nome__icontains=q) | Q(descricao__icontains=q) | Q(tags__contains=[q])`. Ordenação: downloads, rating, recentes.
- **Dependência:** T041
- **Verificação:** Busca por "vendas" retorna agentes de vendas

### T046 — Sidebar "Explorar Catálogo"
- **Arquivo:** `interface_no_code/templates/wizard_designer.html`
- **Tipo:** UI
- **Estimativa:** 2h
- **Descrição:** Sidebar colapsável. Cards com nome, rating, downloads. Botão "Usar este agente" → importa configuração.
- **Dependência:** T045
- **Verificação:** Sidebar aparece; agentes listados; import funciona

### T047 — Templates meta-agente
- **Arquivo:** `skills/data/meta_agents.json` (novo)
- **Tipo:** conteúdo
- **Estimativa:** 2h
- **Descrição:** 3 templates: "Criador de Agentes", "Analista de Dados", "Suporte ao Cliente". Cada um com blueprint, ferramentas, regras.
- **Dependência:** T041
- **Verificação:** Templates importáveis; funcionam

### T048 — Badge "Cache ativo"
- **Arquivo:** `interface_no_code/templates/chat_teste.html`
- **Tipo:** UI
- **Estimativa:** 0.5h
- **Descrição:** `if tenant.llm_cache_enabled: <span class="badge cache">Cache ativo</span>`. Verde se ativo, cinza se off.
- **Dependência:** T008
- **Verificação:** Badge aparece conforme toggle

### T049 — Testes catálogo
- **Arquivo:** `skills/tests/test_catalog.py` (novo)
- **Tipo:** teste
- **Estimativa:** 2h
- **Descrição:** 10 testes: CRUD, permissões, busca, import, export, rating, downloads
- **Dependência:** T043
- **Verificação:** `pytest` passa 10/10

### T050 — Testes integração final
- **Arquivo:** `tests/test_feature_007_integration.py` (novo)
- **Tipo:** teste
- **Estimativa:** 3h
- **Descrição:** 15 testes end-to-end: requirement → workflow → streaming → cache → catalog
- **Dependência:** todos
- **Verificação:** `pytest` passa 15/15

### T051 — Update README
- **Arquivo:** `README.md`
- **Tipo:** docs
- **Estimativa:** 1h
- **Descrição:** Adicionar seção "Feature 007: Orchestration" com: RequirementAgent, Workflows, Streaming, Cache, Catalog.
- **Dependência:** todos
- **Verificação:** README reflete nova funcionalidade

### T052 — Review final
- **Arquivo:** todos
- **Tipo:** review
- **Estimativa:** 2h
- **Descrição:** Revisão de código: sem `TODO`, sem `print()`, sem secrets, migrations OK, testes passando.
- **Dependência:** todos
- **Verificação:** Checklist completo

---

## Resumo por Fase

| Fase | Actions | Estimativa Total |
|------|---------|------------------|
| 1 — Fundação | T001-T010 | 15h |
| 2 — Multi-Agente | T011-T021 | 20h |
| 3 — YAML + Builder | T022-T031 | 25h |
| 4 — Streaming SSE | T032-T040 | 17h |
| 5 — Catálogo + Polish | T041-T052 | 19h |
| **Total** | **52 actions** | **96h (~12 dias úteis)** |

---

**Actions aprovadas pelo debate. Score: 9/10.**
