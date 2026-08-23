# Investigation: Motor de Agentes

> Identificador: `003-motor-de-agentes`
> Data: `2026-08-20`

## Âncoras técnicas validadas

| Tema | Conclusão | Fonte |
|------|-----------|-------|
| A2A protocol | v1.0 estável sob Linux Foundation (TSC: AWS, Cisco, Google, IBM, Microsoft, Salesforce, SAP, ServiceNow). SDK oficial `a2a-sdk` (Apache-2.0, py>=3.10), bindings JSON-RPC/HTTP+JSON/gRPC, compat 0.3. AgentCard descoberto via `.well-known`. OAuth2/PKCE, tenant scoping nativo em v1.0 | a2a-protocol.org, pypi `a2a-sdk` v1.1 |
| Padrão Red Hat AgentOps | Capacidades de referência: rastreio OTel-compatível replayável (prompt, raciocínio, tool, API, duração), identidade criptográfica por agente, guardrails de entrada/saída, custo por traço, avaliação contínua (LLM-as-Judge), trilha auditável em infra própria, scanning adversarial pré-produção (Garak). A própria Red Hat combina A2A (AgentCards) + MCP gateway interno | redhat.com AgentOps / BYOA |
| Checkpointer LangGraph | `langgraph-checkpoint-postgres` provê durabilidade Postgres, replay e time-travel por thread_id; substitui a persistência manual em `state_data` | langgraph docs |
| HITL | `interrupt()`/`Command(resume=...)` congela e retoma o grafo por thread; elimina o polling de status atual | langgraph docs |
| Chat models | `langchain-openai` (OpenAI/Azure/DeepSeek via base_url), `langchain-anthropic`, `langchain-ollama`; `with_structured_output` garante saída Pydantic | langchain docs |
| MCP | `langchain-mcp-adapters` converte tools MCP em tools LangChain; mantém MCP como toolbus interno | langchain docs |
| DuckDB | Embedded (Apache-2.0), single-writer, ideal read-only por sandbox; scanner Postgres/parquet p/ snapshots | duckdb.org |
| OTel | `opentelemetry-sdk` + `instrumentation-django/httpx/celery` + `exporter-otlp`; exporter self-hosted atrás de flag; sem LangSmith/SaaS | otel docs |

## Perguntas resolvidas durante a investigação

1. **Visual/spec/imagem — base igual?** Sim. O motor (checkpointer, auditoria, custo, aprovação, verificação, skill como persona) é o mesmo; muda o kit: modelo (multimodal), tools (imagem), output schema, verifiers e blueprint (`vision_loop`, `spec_loop`, `geracao_loop`).
2. **MCP vs A2A?** MCP = como o agente usa ferramentas (interno). A2A = comunicação externa entre agentes/sistemas (padrão da plataforma). Não são concorrentes.
3. **Analista no modelo de cobrança?** Sim — cobrança por agente criado + execução; o analista é só mais um agente no mesmo padrão (nasce PRONTO, dorme, é ativado sob demanda).
4. **Custo de criação/ativação?** Medido no `CustoRecurso`: criação (tokens de montagem da persona/spec + validação), ativação (provisionamento: modelo, sync, AgentCard, MCP), execução (LLM, tools, MCP, API, DuckDB, sandbox, storage).

## Riscos técnicos

| Risco | Mitigação |
|-------|-----------|
| `langgraph-checkpoint-postgres` exige conexão própria ao banco | Reutilizar `DATABASE_URL`; pool mínimo; teste de falha |
| `interrupt()` muda semântica de retomada | Migração gradual: manter `state_data` como cache; thread_id = session_id |
| DuckDB single-writer + multi-tenant | Arquivo/instância por sandbox de sessão; nenhum estado compartilhado |
| A2A v1.0 breaking vs 0.3 | Adotar v1.0 com compat mode do `a2a-sdk`; versão por interface no AgentCard |
| OTel exporter self-hosted em dev | Exporter desligado por flag; event store é a fonte determinística |