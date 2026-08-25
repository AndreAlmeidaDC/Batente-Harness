# Requirements — Feature 007: Orchestration + Agentes

> **Inspiração:** BeeAI (Linux Foundation) — gaps identificados no comparativo.
> **Status:** Todos os 6 debates multi-agente concluídos (score 9+).
> **Princípio:** Simplicidade para leigos. Zero código visível ao usuário final.

---

## Resumo da Análise

A Feature 007 implementa 6 módulos novos inspirados no BeeAI, integrados ao
motor ReAct existente (`react_loop.py`) e ao Designer (Wizard):

| Gap | Solução Debateada | Score |
|-----|-------------------|-------|
| RequirementAgent | `gates_config["requirement"]` no `_gate()` | 10/10 |
| AgentWorkflow | `AgentWorkflow` + `HandoffTool` + sub-sessões | 9/10 |
| YAML Workflows | `WorkflowEngine` → `StateGraph` com YAML | 9/10 |
| SSE Streaming | `StreamingHttpResponse` + `threading.Thread` | 9/10 |
| Cache LLM | Redis content-hash via `RoteadorLLM` wrapper | 9/10 |
| Agent Catalog | `AgentCatalogEntry` + JSON export/import | 9/10 |

---

## 1. RequirementAgent — Regras Declarativas

### FR-R01: Campo `requirement_text` no `gates_config`
- Tipo: `dict` com chave `"tipo": "requirement"` dentro de `gates_config`
- Conteúdo: `{ "tipo": "requirement", "texto": "...", "validar_em": "gate" | "antes_do_gate" }`
- Validação: `Texto Obrigatório` (não aceitar vazio)

### FR-R02: Template de Wizard (4 cards PT-BR)
- Card 1: "Sempre fale em português"
- Card 2: "Use tom profissional"
- Card 3: "Não invente dados"
- Card 4: "Confirme antes de ações destrutivas"
- Formato: `{"condicoes": ["fale em português", "tom profissional", ...], "ação_se_violar": "avisar_e_parar"}`

### FR-R03: Validação no nó `_gate()` do `react_loop.py`
- Antes de prosseguir, o nó `_gate()` verifica se existe `requirement` em `gates_config`
- Se existir, valida se o `AgentState["messages"]` cumpre as regras
- Se violado: retorna `StepOutcome(error="Requirement violado: {descrição}")`
- Se ok: segue o fluxo normal

### FR-R04: Editor visual no Wizard
- Toggle "Adicionar regras de comportamento"
- Textarea com auto-complete de regras pré-definidas
- Preview: "O agente vai seguir estas regras: ..."

### FR-R05: Auditoria
- Log em `SecurityEvent` quando requirement é violado
- Campo `requirement_violations` em `AgentSession` (contagem)

---

## 2. AgentWorkflow — Orquestração Multi-Agente

### FR-W01: Modelo `AgentWorkflow`
```python
class AgentWorkflow(TenantModel):
    nome = CharField(max_length=200)
    descricao = TextField(blank=True)
    is_active = BooleanField(default=True)
    created_by = ForeignKey(Employee, ...)
    versao = IntegerField(default=1)
```

### FR-W02: Modelo `WorkflowAgent`
```python
class WorkflowAgent(TenantModel):
    workflow = ForeignKey(AgentWorkflow, related_name='agents')
    template = ForeignKey(AgentTemplate, on_delete=CASCADE)
    ordem = PositiveIntegerField()
    papel = CharField(max_length=100)  # "pesquisador", "redator", "revisor"
    config = JSONField(default=dict)  # params específicos do step
```

### FR-W03: `HandoffTool` como ferramenta ToolBus
- Nome: `"handoff"`
- Parâmetros: `{ "destino": "nome_do_agente", "mensagem": "...", "contexto": {...} }`
- Implementação: cria sub-sessão (`AgentSession(parent= sessao_pai)`)
- Retorna: `{ "status": "handoff_ok", "resultado": "...", "agente": "..." }`
- Visível no Designer como card: "Transferir para outro agente"

### FR-W04: Executor `RuntimeMultiAgent`
- Local: `agente_runtime/runtime_multi_agent.py`
- Algoritmo: sequencial por `ordem`
- Estado compartilhado: `WorkflowState` (dict com `messages`, `resultados`, `contexto`)
- Se agente N falha: retorna erro com `rollback_desde: N-1`
- Timeout por agente: 120s (configurável)

### FR-W05: Sub-sessões
- `AgentSession` ganha FK `parent = ForeignKey(self, null=True)`
- Sub-sessão herda `tenant` e `blueprint_config` do pai
- Trace completo visível no DetailView da sessão pai
- Quando WorkflowAgent termina: `HandoffTool` grava resultado no `WorkflowState`

---

## 3. YAML Workflows — Declarativo

### FR-Y01: Schema YAML mínimo
```yaml
versao: 1
nome: "Pipeline de Análise"
descrica: "Fluxo de 3 etapas"
entrypoint: passo_1

passos:
  passo_1:
    tipo: llm
    agente: pesquisador
    prompt: "Pesquise sobre {{tema}}"
    proximo: passo_2
  passo_2:
    tipo: tool
    ferramenta: web_search
    args:
      query: "{{passo_1.resultado}}"
    proximo: passo_3
  passo_3:
    tipo: condition
    condicao: "{{passo_2.resultado | length > 100}}"
    sim: aprovado
    nao: passo_1
  aprovado:
    tipo: approval
    mensagem: "Aprovar resultado?"
    proximo: fim
  fim:
    tipo: end
```

### FR-Y02: Tipos de step
| Tipo | Descrição | Campos obrigatórios |
|------|-----------|---------------------|
| `llm` | Chama LLM com prompt | `agente`, `prompt` |
| `tool` | Chama ToolBus | `ferramenta`, `args` |
| `condition` | If/else sobre estado | `condicao`, `sim`, `nao` |
| `approval` | Pausa para humano | `mensagem` |
| `gate` | Validação obrigatória | `validacao` (regras) |
| `end` | Fim do fluxo | — |

### FR-Y03: Interpolação de variáveis
- Sintaxe: `{{state.variavel}}` ou `{{passo_N.resultado}}`
- Escape: `{{"{{literal}}"}}`
- Validação: erro claro se variável não existe

### FR-Y04: `WorkflowEngine`
- Local: `agente_runtime/workflow_engine.py`
- Input: YAML string ou dict
- Output: LangGraph `StateGraph` compilado
- Se `yaml安全保障_error`: retorna erro com linha número
- Suporte a `sub-workflow`: `tipo: workflow` com `arquivo: "outra.yaml"`

### FR-Y05: Builder visual
- No Wizard: toggle "Modo YAML" vs "Modo Visual"
- Visual: cards conectados por setas
- YAML: editor com syntax highlight e validação
- Sync: alterações em um modo atualizam o outro

---

## 4. SSE Streaming — Respostas em Tempo Real

### FR-S01: Endpoint `stream_chat`
- URL: `/designer/sessao/<session_id>/stream/`
- Método: POST com `{"mensagem": "..."}`
- Response: `StreamingHttpResponse` com `text/event-stream`
- Eventos: `token`, `step_start`, `step_end`, `error`, `done`

### FR-S02: Implementação com threading
```python
# Não usar ASGI — manter compatibilidade WSGI
t = threading.Thread(target=_run_stream, args=(queue, session, msg))
t.start()
for event in iter(queue.get, None):
    yield f"data: {json.dumps(event)}\n\n"
```

### FR-S03: Integração com `graph.astream_events`
- `react_loop.py` já usa LangGraph — usar `graph.astream_events()`
- Cada evento traduzido para formato SSE:
  - `on_chat_model_stream` → `{tipo: "token", conteudo: "..."}`
  - `on_tool_start` → `{tipo: "tool_call", ferramenta: "..."}`
  - `on_tool_end` → `{tipo: "tool_result", resultado: "..."}`
  - `on_chain_end` → `{tipo: "done", resultado: "..."}`

### FR-S04: Fallback POST + reload
- Se browser não suporta SSE (IE11): POST normal + reload automático
- Header: `X-Supports-SSE: true` no request
- JS: `EventSource` com fallback para `fetch().then()`

### FR-S05: Segurança
- Autenticação via session cookie (mesmo que chat normal)
- Rate limiting: 5 streams simultâneos por tenant
- Timeout: 300s máximo por stream
- Log em `SecurityEvent`: `stream_open`, `stream_close`, `stream_error`

### FR-S06: UI — indicador de "digitando"
- CSS animation: 3 dots pulsantes
- Desaparece quando primeiro token chega
- Mensagem "Processando..." enquanto step não tem token

---

## 5. Cache LLM — Economia de Tokens

### FR-C01: `LLMCache`
- Local: `billing_byok/services/cache.py`
- Chave Redis: `llc:{tenant_id}:{hash_conteudo}`
- TTL: 3600s (1 hora, configurável)
- Hash: SHA-256 de `modelo + system_prompt + mensagem + temperature`

### FR-C02: Integração transparente
- `RoteadorLLM.chamar()` verifica cache antes de chamar API
- Se hit: retorna resposta cacheada, loga `cache_hit: true` em `CustoRecurso`
- Se miss: chama API, grava no cache, loga `cache_hit: false`
- Flag em `AgentSession`: `usou_cache = BooleanField(default=False)`

### FR-C03: Invalidação
- TTL automático (1h)
- Manual: endpoint `/admin/llm-cache/flush/<tenant_id>/`
- Por modelo: flush só de um provedor específico
- Dashboard: "Tokens economizados hoje: X (R$ Y)"

### FR-C04: Métricas
- `CustoRecurso` ganha campos:
  - `cache_hit = BooleanField(default=False)`
  - `tokens_economizados = IntegerField(default=0)`
- Dashboard: gráfico "Economia por cache" (últimos 7 dias)
- Badge: "💰 Cache ativo" no StatusBadge do chat

### FR-C05: Controle por tenant
- Toggle em `Tenant`: `llm_cache_enabled = BooleanField(default=True)`
- Se desabilitado: bypass direto (sem overhead de lookup)
- Super Admin pode forçar flush global

---

## 6. Agent Catalog — Marketplace de Templates

### FR-K01: Modelo `AgentCatalogEntry`
```python
class AgentCatalogEntry(TenantModel):
    nome = CharField(max_length=200)
    descricao = TextField()
    nivel = CharField(max_length=20, choices=[
        ('public', 'Público'),
        ('enterprise', 'Corporativo'),
        ('department', 'Departamento'),
        ('private', 'Privado'),
    ])
    tags = JSONField(default=list)  # ["vendas", "suporte", "rh"]
    template = ForeignKey(AgentTemplate, on_delete=CASCADE)
    autor = ForeignKey(Employee, ...)
    downloads = PositiveIntegerField(default=0)
    rating = FloatField(default=0)
```

### FR-K02: Modelo `CatalogCategory`
```python
class CatalogCategory(TenantModel):
    nome = CharField(max_length=100)
    slug = SlugField(unique=True)
    descricao = TextField(blank=True)
    icone = CharField(max_length=50)  # ícone Lucide
```

### FR-K03: API JSON
- `GET /api/catalog/` — lista (com filtros: nivel, tags, busca)
- `POST /api/catalog/import/` — importa JSON
- `GET /api/catalog/<id>/export/` — exporta JSON
- Formato JSON:
```json
{
  "versao": 1,
  "agente": {
    "nome": "Assistente de Vendas",
    "descricao": "...",
    "blueprint": {...},
    "ferramentas": [...],
    "regras": [...]
  }
}
```

### FR-K04: Permissões
- `public`: qualquer tenant vê (compartilhado)
- `enterprise`: só employees do mesmo tenant
- `department`: só employees do departamento
- `private`: só o autor

### FR-K05: Busca e filtros
- Full-text search: `nome`, `descricao`, `tags`
- Filtro: nivel, tags, rating
- Ordenação: downloads, rating, recentes
- Sidebar do Designer: "Explorar Catálogo" com cards

### FR-K06: Templates meta-agente
- "Criador de Agentes": instruções para criar agentes seguindo padrões
- "Analista de Dados": configuração com ferramentas de análise
- "Suporte ao Cliente": workflow de atendimento com approval

---

## Requisitos Não-Funcionais

| ID | Requisito | Meta |
|----|-----------|------|
| NF-01 | Performance workflow | < 2s para workflow de 5 steps |
| NF-02 | Cache hit rate | > 60% para queries repetidas |
| NF-03 | SSE latency | < 100ms para primeiro token |
| NF-04 | Catalog search | < 500ms para busca full-text |
| NF-05 | Requirement validation | < 50ms por step |
| NF-06 | Sub-sessões | máximo 10 níveis de profundidade |
| NF-07 | Workflow steps | máximo 20 steps por workflow |
| NF-08 | Handoffs | máximo 5 handoffs por sessão |

---

## Decisões de Implementação (Pós-Debate)

1. **Sem alteração no `AgentTemplate`** — tudo vai em `gates_config` e modelos novos
2. **WSGI + threading** para SSE (compatibilidade com deploy atual)
3. **Redis** para cache (já em `docker-compose.yml`)
4. **JSON schema** para workflows YAML (validação antes de executar)
5. **Sub-sessões com FK parent** (não nested sessions)
6. **HandoffTool como ferramenta ToolBus** (não como step especial do LangGraph)

---

**Score final do debate:** 9.5/10 — Pronto para código.
