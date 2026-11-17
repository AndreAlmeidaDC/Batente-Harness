# Regras sob Vigilância — 003-motor-de-agentes

> Feature: `003-motor-de-agentes`

## Watch principal

| ID | Origem | Regra esperada | Tipo | Sinal de violação |
|----|--------|----------------|------|-------------------|
| W001 | legacy-impact.md | `AgentSpec` (Pydantic) com allowlist de ferramentas, gates, verificadores | presença | Model `AgentSpec` ausente ou sem campos obrigatórios |
| W002 | legacy-impact.md | Checkpointer Postgres com thread_id, replay, time-travel | presença | Checkpointer não suporta replay de thread |
| W003 | legacy-impact.md | Aprovação via `interrupt()`/`Command(resume)` (fim do polling) | presença | Código ainda usa polling para aprovação |
| W004 | legacy-impact.md | Event store `AgentTraceEvent` com nó, LLM, tool, gate | presença | Traces não gravam nós/tool/gate |
| W005 | legacy-impact.md | `CustoRecurso` mede criação, ativação, execução | presença | Mediçāo de custo ausente ou incompleta |
| W006 | legacy-impact.md | Blueprints registrados no `BlueprintRegistry` | presença | Blueprint não resolvido pelo registry |
| W007 | legacy-impact.md | ToolBus converte ferramentas para `@tool` com schema Pydantic | presença | Tools sem schema Pydantic válido |
| W008 | legacy-impact.md | Bridge MCP com STDIO/SSE/Streamable HTTP via `langchain-mcp-adapters` | presença | Bridge MCP não usa `langchain-mcp-adapters` |
| W009 | legacy-impact.md | Nós de gate de aprovação e verificação determinísticos | presença | Nós de gate não determinísticos ou ausentes |
| W010 | legacy-impact.md | Guardrails de entrada/saída + identidade por agente | presença | Guardrails não validam entrada/saída |
| W011 | legacy-impact.md | Rastreio replayável por sessão (prompt, raciocínio, tools, resposta) | presença | Traces não incluem prompt/resposta |
| W012 | legacy-impact.md | Servidor/cliente A2A com AgentCards e delegation log | presença | A2A sem registro de delegação |

## Observações (sem peso de regressão)

Todas as 91 ações da feature foram implementadas nesta rodada (stubs + código real).

## Histórico de re-extrações

*Inicialmente vazio.*

## Arquivadas

*Inicialmente vazio.*
