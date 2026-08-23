# Roadmap: Motor de Agentes

> Identificador: `003-motor-de-agentes`
> Data: `2026-08-20`

## Fase 0 — Fundação do harness por agente

- AgentSpec declarativo (Pydantic) + parser de SKILL.md (frontmatter no padrão Anthropic)
- Checkpointer Postgres do LangGraph (durabilidade, replay, time-travel)
- `ServicoDeModelos` (fábrica de chat models por tenant/agente) + `TenantModelConfig` + FK em `AgentTemplate`
- Aprovação humana nativa via `interrupt()` (fim do polling)
- Event store `AgentTraceEvent` + medição `CustoRecurso` (criação, ativação, execução)

## Fase 1 — Kits (blueprints) e ToolBus

- Blueprint `react_loop` (default) com saída estruturada (Pydantic)
- Blueprints `vision_loop`, `spec_loop`, `geracao_loop` (mesma base, kits distintos)
- ToolBus LangChain (`@tool`) + bridge MCP (`langchain-mcp-adapters`) + allowlist por agente
- Nós determinísticos de gate de aprovação e verificação (feedback com limite de correções)

## Fase 2 — Analista de dados (DuckDB)

- Skill `analista-dados` (PRONTA por padrão, dorme até ativação)
- App `analise`: engine DuckDB embedded, ingestão de uploads, snapshot read-only do Postgres com período do usuário
- Tool `analise_sql` (read-only, sandbox, isolamento por tenant)
- Teste barato do Challenger: 1 CSV + 1 snapshot + 5 queries + medição

## Fase 3 — Observabilidade self-hosted (padrão Red Hat AgentOps)

- OTel SDK + instrumentações (django, celery, httpx) + exporter self-hosted
- Rastreio replayável por sessão (prompt, raciocínio, tools, resposta, duração, custo)
- Identidade por agente; guardrails de entrada/saída; avaliação contínua (LLM-as-Judge)
- Painéis a partir do event store

## Fase 4 — Protocolo A2A

- App `a2a/`: servidor (expor agentes), cliente (chamar outros), registro de AgentCards
- Tasks/artifacts A2A mapeando sessões; OAuth2/PKCE; tenant scoping
- MCP permanece como toolbus interno

## Fase 5 — Skill-criadora, designer e testes

- Skill `criador-de-skills` no padrão Anthropic (valida e publica personalidades)
- Designer no-code expõe kit, tools, gates, output schema e modelo; compila AgentSpec + SKILL.md
- Testes de determinismo (mesma entrada → mesma transição), replay via checkpointer, isolamento multi-tenant no DuckDB, auditoria completa