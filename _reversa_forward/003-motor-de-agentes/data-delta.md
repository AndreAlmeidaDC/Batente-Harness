# Data-Delta: Motor de Agentes

> Identificador: `003-motor-de-agentes`
> Data: `2026-08-20`

## Novos models

### `billing_byok` — `TenantModelConfig`
| Campo | Tipo | Observação |
|-------|------|-----------|
| id | UUID PK | |
| tenant | FK(Tenant, PROTECT) | isolamento |
| provider | CharField(30) | openai/anthropic/deepseek/azure/ollama |
| model_name | CharField(200) | nome do modelo |
| api_key_vault_ref | CharField(255) | referência, nunca chave em claro |
| api_base_url | CharField(255, blank) | azure/ollama/deepseek custom |
| is_active | Boolean | default True |
| created_at | DateTime auto | |

### `agente_runtime` — `CustoRecurso` (medição; consolidação para faturas em `billing_byok`)
| Campo | Tipo | Observação |
|-------|------|-----------|
| id | BigAuto PK | |
| tenant / department | FK | escopo |
| agent_template | FK(AgentTemplate, SET_NULL, null) | opcional |
| session | FK(AgentSession, SET_NULL, null) | opcional |
| momento | CharField(30) | criacao/ativacao/execucao |
| recurso | CharField(50) | llm/tool/mcp/api/duckdb/sandbox/storage |
| provedor / modelo | CharField, blank | quando LLM |
| quantidade | Decimal(16,4) | tokens/req/seg/bytes conforme recurso |
| unidade | CharField(20) | tokens/requisicoes/segundos/bytes |
| custo | Decimal(12,6) | valor em USD |
| evento | FK(AgentTraceEvent, SET_NULL, null) | rastreabilidade |
| created_at | DateTime auto | |

> Nota: `CustoRecurso` vive em `agente_runtime` (coeso com o event store), evitando dependência circular `billing_byok ↔ agente_runtime` nas migrações. A consolidação para `Invoice` acontece em serviço de billing que lê a tabela.

### `agente_runtime` — `AgentTraceEvent` (event store)
| Campo | Tipo | Observação |
|-------|------|-----------|
| id | BigAuto PK | |
| session | FK(AgentSession, CASCADE) | |
| turn | PositiveInteger | |
| tipo | CharField(30) | no/llm/tool/gate/aprovacao/verificacao |
| no | CharField(100, blank) | nó do grafo |
| detalhe | JSONField | payload sanitizado (sem segredos) |
| custo | Decimal(12,6) | custo do evento |
| duracao_ms | Integer, blank | |
| created_at | DateTime auto | |

### `agente_runtime` — `AgentTemplate` (alterado)
| Campo | Tipo | Mudança |
|-------|------|---------|
| blueprint | CharField(100, default='react_loop') | novo — kit escolhido no designer |
| tool_allowlist | JSONField(default=list) | novo — imposto em código |
| output_schema | JSONField(blank) | novo — schema Pydantic serializado |
| gates_config | JSONField(default=dict) | novo — gates e limites |
| model_config | FK(TenantModelConfig, SET_NULL, null) | novo — modelo por agente |
| life_status | CharField(30, default='PRONTO') | novo — RASCUNHO/PRONTO/ATIVO/PAUSADO/DESATIVADO |

## Compatibilidade com dados existentes

- `AgentSession.state_data` mantido como cache; a fonte de verdade passa ao checkpointer Postgres (thread_id = session_id).
- Migração reversível: nada é apagado; novos campos com defaults não-destrutivos.

## Migrações

- `billing_byok/migrations/0002_...` — TenantModelConfig, CustoRecurso
- `agente_runtime/migrations/0002_...` — AgentTraceEvent, campos de AgentTemplate