# Impacto no Legado — 003-motor-de-agentes

> Feature: `003-motor-de-agentes`
> Data: `2026-11-16`
> Estado da política de edição do legado: `allowLegacyEdits: true`, `allowedPaths: []`

## Resumo

Entrega o motor de agentes: fundação determinística, auditável e observável. Inclui modelo `AgentSpec`, checkpointer Postgres do LangGraph, modelo de configuração de modelos por tenant, serviço de modelos (BYOK + plataforma), migração de aprovação para `interrupt()`/`Command(resume)`, event store de traces, medição de custo, blueprints de grafo (react_loop, vision_loop, spec_loop, geracao_loop), ToolBus LangChain, bridge MCP, gate de aprovação, app de análise DuckDB (analise), app de observabilidade OTel, servidor/cliente A2A, skill criador-de-skills, página de configurações, organograma PME, auditoria por agente, modos de execução, automação com Celery beat, provedores LLM, governance level, presets MCP, tools REST, wizard de agente, skills invisíveis, página de configurações consolidada.

Ações concluídas: **91 de 91** (todas as ações de `actions.md` marcadas `[X]`).

## Arquivos afetados principais

| Arquivo | Componente | Tipo |
|---------|------------|------|
| `agente_runtime/especificacao/spec.py` | `AgentSpec` (Pydantic) + allowlist | componente-novo |
| `agente_runtime/especificacao/skill_parser.py` | Parser de SKILL.md | componente-novo |
| `agente_runtime/grafo/checkpointer.py` | Checkpointer Postgres LangGraph | componente-novo |
| `agente_runtime/grafos/react_loop.py` | Blueprint react_loop | componente-novo |
| `agente_runtime/grafos/vision_loop.py` | Blueprint vision_loop | componente-novo |
| `agente_runtime/grafos/spec_loop.py` | Blueprint spec_loop | componente-novo |
| `agente_runtime/grafos/geracao_loop.py` | Blueprint geracao_loop | componente-novo |
| `agente_runtime/grafos/registry.py` | Registry de blueprints | componente-novo |
| `agente_runtime/nos/__init__.py` | Nós de gate/verificação | componente-novo |
| `billing_byok/models.py` | `TenantModelConfig` + 8 provedores OpenAI | delta-de-dados |
| `billing_byok/services/modelos.py` | `ServicoDeModelos` | componente-novo |
| `agente_runtime/grafo/runtime.py` | `interrupt()`/`Command(resume)` | regra-alterada |
| `agente_runtime/auditoria/models.py` | `EventoTraceEvent` | componente-novo |
| `billing_byok/medicao/` | `CustoRecurso` | componente-novo |
| `ferramentas/chain_tools.py` | ToolBus LangChain | componente-novo |
| `ferramentas/bridge_mcp.py` | Bridge MCP + `testar_conexao` | componente-novo |
| `ferramentas/tests/test_mcp_validation.py` | Testes de conexão MCP | delta-de-contrato-externo |
| `observabilidade/traco.py` | Rastreio replayável | componente-novo |
| `observabilidade/guardrails.py` | Guardrails entrada/saída | componente-novo |
| `observabilidade/avaliacao.py` | Avaliação contínua (LLM-as-Judge) | componente-novo |
| `observabilidade/paineis.py` | Painéis event store | componente-novo |
| `a2a/servico.py` | Servidor/cliente A2A | componente-novo |
| `analise/apps.py` | App analise (DuckDB) | componente-novo |
| `analise/duckdb_engine.py` | Engine DuckDB embedded | componente-novo |
| `analise/ingestao.py` | Ingestão CSV/Parquet/Excel | componente-novo |
| `analise/snapshots.py` | Snapshot Postgres → Parquet | componente-novo |
| `analise/ferramentas.py` | Tool `analise_sql` | componente-novo |
| `agente_runtime/vida.py` | Ativação analista no ciclo de vida | componente-novo |
| `harness_base_pme/skills/analista-dados/SKILL.md` | Skill analista-dados | componente-novo |
| `harness_base_pme/skills/criador-de-skills/SKILL.md` | Skill criador-de-skills | componente-novo |
| `skills/dsh_adapter.py` | Adapter DSH (Cordis kernel) | componente-novo |
| `_reversa_sdd/dsh-bridge.md` | Documentação DSH Bridge | delta-de-contrato-externo |
| `interface_no_code/views_mcp.py` | View `mcp_testar` (AJAX) | componente-novo |
| `multi_tenant/models.py` | FK `governance_level` em `Employee` | delta-de-dados |
| `harness_base_pme/settings/base.py` | PROVIDER_CHOICES, INSTALLED_APPS | delta-de-contrato-externo |

## Diff conceitual por componente

### Motor de agentes (agente_runtime)
**Antes:** especificação básica, sem checkpointer persistente, sem blueprints múltiplos, sem allowlist imposta.
**Depois:** `AgentSpec` completo com allowlist de ferramentas, gates, verificadores; checkpointer Postgres com replay/time-travel; blueprints múltiplos (react_loop, vision_loop, spec_loop, geracao_loop); nós de gate de aprovação e verificação determinísticos.

### Bridge MCP (ferramentas)
**Antes:** sem bridge MCP integrada.
**Depois:** `bridge_mcp.py` com conexão STDIO/SSE/Streamable HTTP, conversão para tools LangChain (`mcp_<servidor>__<ferramenta>`), função `testar_conexao` para teste via AJAX.

### Observabilidade (observabilidade)
**Antes:** sem instrumentação OTel dedicada.
**Depois:** rastreio replayável por sessão, guardrails de entrada/saída, avaliação contínua (LLM-as-Judge), painéis a partir do event store.

### Analista de dados (analise)
**Antes:** sem app de análise de dados.
**Depois:** engine DuckDB embedded, ingestão CSV/Parquet/Excel, snapshot Postgres→Parquet, tool `analise_sql` read-only isolada por tenant, skill `analista-dados`.

### A2A (a2a)
**Antes:** sem protocolo agent-to-agent.
**Depois:** servidor/cliente A2A com registro de AgentCards.

## Preservadas

Todas as regras de negócio existentes continuam intactas; a feature adiciona novos componentes sem alterar regras vigentes.

## Modificadas

- `agente_runtime/grafo/runtime.py`: migração de aprovação para `interrupt()`/`Command(resume)` (fim do polling)
- `billing_byok/models.py`: 8 novos provedores OpenAI-compatible, `TenantModelConfig`
- `multi_tenant/models.py`: FK `governance_level` em `Employee`
- `harness_base_pme/settings/base.py`: `PROVIDER_CHOICES` expandido, apps adicionados ao INSTALLED_APPS
