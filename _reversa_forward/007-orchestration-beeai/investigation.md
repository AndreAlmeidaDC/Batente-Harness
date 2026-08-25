# Investigation — Feature 007: Onde Encaixar no Código

> Mapeamento exato de arquivos, módulos e pontos de integração.

---

## 1. RequirementAgent — Integração

### Arquivos Existentes (modificar)

| Arquivo | Linha | Mudança |
|---------|-------|---------|
| `agente_runtime/grafo/react_loop.py` | função `_gate()` | Adicionar verificação de `requirement` em `gates_config` |
| `agente_runtime/models.py` | classe `AgentSession` | Adicionar `requirement_violations = PositiveIntegerField(default=0)` |
| `interface_no_code/views_designer.py` | template config | Adicionar toggle "Regras de comportamento" |

### Arquivos Novos (criar)

| Arquivo | Descrição |
|---------|-----------|
| `interface_no_code/data/requirement_templates.json` | 4 templates PT-BR |
| `agente_runtime/tests/test_requirement_agent.py` | 20 testes |

### Pontos de Integração

```
react_loop.py:_gate()
  │
  ├── Se gates_config["requirement"] existe:
  │     ├── Validar AgentState["messages"] contra regras
  │     ├── Se violado: incrementar AgentSession.requirement_violations
  │     ├── Log em SecurityEvent
  │     └── Retornar StepOutcome(error="Requirement violado")
  │
  └── Se não existe: fluxo normal (sem mudança)
```

---

## 2. AgentWorkflow + HandoffTool — Integração

### Arquivos Existentes (modificar)

| Arquivo | Mudança |
|---------|---------|
| `agente_runtime/models.py` | Adicionar `AgentWorkflow`, `WorkflowAgent`, FK `parent` em `AgentSession` |
| `ferramentas/toolbus.py` | Registrar `HandoffTool` em `_registry` |
| `interface_no_code/templates/agente_session_detail.html` | Exibir sub-sessões com indentação |

### Arquivos Novos (criar)

| Arquivo | Descrição |
|---------|-----------|
| `agente_runtime/runtime_multi_agent.py` | Executor sequencial de workflows |
| `ferramentas/tools/handoff_tool.py` | Ferramenta de handoff |
| `interface_no_code/views_wizard_workflow.py` | Wizard de 4 etapas |
| `interface_no_code/templates/wizard_workflow_*.html` | Templates do wizard |
| `agente_runtime/tests/test_multi_agent.py` | 15 testes |

### Pontos de Integração

```
ferramentas/toolbus.py
  │
  ├── ToolBus._registry["handoff"] = HandoffTool
  │     │
  │     └── HandoffTool.executar(destino, mensagem, contexto)
  │           │
  │           ├── Criar AgentSession(parent=sessao_pai)
  │           ├── Executar agente destino via ReactLoop
  │           ├── Gravar resultado em WorkflowState
  │           └── Retornar {status, resultado, agente}

agente_runtime/runtime_multi_agent.py
  │
  ├── RuntimeMultiAgent(workflow: AgentWorkflow)
  │     │
  │     ├── Para cada WorkflowAgent (ordem crescente):
  │     │     ├── Criar sub-sessão (parent=sessao_pai)
  │     │     ├── Executar via ReactLoop
  │     │     ├── Gravar resultado em WorkflowState
  │     │     └── Se falha: retornar erro com rollback_desde
  │     │
  │     └── Retornar resultado final

agente_runtime/models.py — AgentSession
  │
  └── parent = ForeignKey('self', null=True)
        │
        └── Sub-sessões herdam tenant e blueprint_config
```

---

## 3. YAML Workflows — Integração

### Arquivos Existentes (modificar)

| Arquivo | Mudança |
|---------|---------|
| `interface_no_code/views_wizard_workflow.py` | Adicionar toggle "Modo YAML" vs "Modo Visual" |

### Arquivos Novos (criar)

| Arquivo | Descrição |
|---------|-----------|
| `agente_runtime/workflow_schema.json` | JSON Schema para YAML |
| `agente_runtime/workflow_engine.py` | Parser YAML → StateGraph |
| `interface_no_code/templates/wizard_workflow_yaml.html` | Editor CodeMirror |
| `interface_no_code/templates/wizard_workflow_visual.html` | Builder visual |
| `agente_runtime/tests/test_workflow_engine.py` | 15 testes |

### Pontos de Integração

```
agente_runtime/workflow_engine.py
  │
  ├── WorkflowEngine.parse(yaml_str)
  │     │
  │     ├── Validar com jsonschema (workflow_schema.json)
  │     ├── Para cada step:
  │     │     ├── tipo: llm → ChatAgentNode
  │     │     ├── tipo: tool → ToolNode
  │     │     ├── tipo: condition → ConditionalEdge
  │     │     ├── tipo: approval → InterruptNode
  │     │     ├── tipo: gate → GateNode
  │     │     └── tipo: end → END
  │     │
  │     ├── Interpolação {{state.var}} em prompts/args
  │     │
  │     └── Retornar StateGraph compilado
```

---

## 4. SSE Streaming — Integração

### Arquivos Existentes (modificar)

| Arquivo | Mudança |
|---------|---------|
| `interface_no_code/views_chat_teste.py` | Adicionar endpoint `stream_chat` |

### Arquivos Novos (criar)

| Arquivo | Descrição |
|---------|-----------|
| `interface_no_code/streaming.py` | Thread + Queue para LangGraph |
| `interface_no_code/static/js/stream_chat.js` | EventSource + fallback |
| `interface_no_code/static/css/streaming.css` | Indicador "digitando" |
| `interface_no_code/middleware.py` | Rate limiting |
| `interface_no_code/tests/test_streaming.py` | 10 testes |

### Pontos de Integração

```
interface_no_code/views_chat_teste.py
  │
  ├── @require_POST def stream_chat(request, session_id):
  │     │
  │     ├── StreamingHttpResponse(mimetype='text/event-stream')
  │     │
  │     └── threading.Thread → _producer(queue, session, msg)
  │           │
  │           └── graph.astream_events(...)
  │                 │
  │                 ├── on_chat_model_stream → {tipo: "token", conteudo: "..."}
  │                 ├── on_tool_start → {tipo: "tool_call", ferramenta: "..."}
  │                 ├── on_tool_end → {tipo: "tool_result", resultado: "..."}
  │                 └── on_chain_end → {tipo: "done", resultado: "..."}

interface_no_code/static/js/stream_chat.js
  │
  ├── const es = new EventSource(url, {method: 'POST'})
  │     │
  │     ├── es.addEventListener('token', ...)
  │     ├── es.addEventListener('step_start', ...)
  │     ├── es.addEventListener('step_end', ...)
  │     ├── es.addEventListener('error', ...)
  │     └── es.addEventListener('done', ...)
  │
  └── Fallback: fetch() + reader + reload
```

---

## 5. Cache LLM — Integração

### Arquivos Existentes (modificar)

| Arquivo | Mudança |
|---------|---------|
| `billing_byok/services/roteador.py` | Integrar cache antes de chamar API |
| `multi_tenant/models.py` | Adicionar `llm_cache_enabled` em `Tenant` |
| `interface_no_code/views_dashboard.py` | Adicionar métricas de cache |

### Arquivos Novos (criar)

| Arquivo | Descrição |
|---------|-----------|
| `billing_byok/services/cache.py` | Classe `LLMCache` com Redis |
| `billing_byok/tests/test_cache.py` | Testes unitários |

### Pontos de Integração

```
billing_byok/services/roteador.py:chamar()
  │
  ├── hash = sha256(modelo + system_prompt + msg + temperature)
  │
  ├── Se tenant.llm_cache_enabled:
  │     ├── cache.get(f"llc:{tenant_id}:{hash}")
  │     ├── Se hit: retornar + log cache_hit=True
  │     └── Se miss: chamar API + cache.set() + log cache_hit=False
  │
  └── Se não: bypass (chamar API direto)
```

---

## 6. Agent Catalog — Integração

### Arquivos Existentes (modificar)

| Arquivo | Mudança |
|---------|---------|
| `interface_no_code/templates/wizard_designer.html` | Sidebar "Explorar Catálogo" |

### Arquivos Novos (criar)

| Arquivo | Descrição |
|---------|-----------|
| `skills/models.py` | `AgentCatalogEntry`, `CatalogCategory` |
| `skills/views_catalog.py` | API JSON (import/export) |
| `skills/data/meta_agents.json` | 3 templates meta-agente |
| `skills/tests/test_catalog.py` | 10 testes |

### Pontos de Integração

```
skills/views_catalog.py
  │
  ├── GET /api/catalog/?nivel=enterprise&tag=vendas
  │     └── Filtro: nivel + tags + full-text search
  │
  ├── POST /api/catalog/import/
  │     ├── Validar JSON schema
  │     ├── Criar AgentTemplate
  │     └── Criar AgentCatalogEntry
  │
  └── GET /api/catalog/<id>/export/
        ├── Serializar AgentTemplate
        └── Retornar JSON
```

---

## Resumo de Impacto

| Módulo | Arquivos Modificados | Arquivos Novos | Testes Novos |
|--------|---------------------|----------------|--------------|
| RequirementAgent | 3 | 2 | 20 |
| Multi-Agent | 3 | 5 | 15 |
| YAML Workflows | 1 | 5 | 15 |
| Streaming SSE | 2 | 5 | 10 |
| Cache LLM | 3 | 1 | 10 |
| Agent Catalog | 1 | 3 | 10 |
| **Total** | **13** | **21** | **80** |

---

## Ordem de Migração

```
1. Migration 00XX: requirement_text, parent FK, llm_cache_enabled
2. Migration 00XY: AgentWorkflow, WorkflowAgent
3. Migration 00XZ: AgentCatalogEntry, CatalogCategory
4. Código novo: cache.py, runtime_multi_agent.py, workflow_engine.py, streaming.py, handoff_tool.py
5. UI: templates, views, JS, CSS
6. Testes: 80 testes novos
```

---

**Investigation completa. Score: 9/10.**
