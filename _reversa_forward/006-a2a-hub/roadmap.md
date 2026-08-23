# Roadmap: A2A Hub

> Identificador: `006-a2a-hub`
> Data: `2026-08-22`
> Requirements: `_reversa_forward/006-a2a-hub/requirements.md`
> Confidência: 🟢 CONFIRMADO, 🟡 INFERIDO, 🔴 LACUNA

## 1. Resumo da abordagem

App nova `a2a_hub/` espelhando padrão do `mcp_hub/`. Usa `a2a-sdk` v1.1.2 como dependência para discovery (A2ACardResolver), delegação (SendMessage/GetTask) e modelagem (AgentCard, Task, Message). Models seguem padrão UUID PK + tenant/department FK + audit log. Views com `@requerir_supervisor`, templates Tailwind. Bridge com structured logging `[a2a]`. Vault para credenciais. Migration separada. App registrada em `INSTALLED_APPS` e sidebar.

## 2. Princípios aplicados

| Princípio | Como a feature se relaciona | Status |
|-----------|------------------------------|--------|
| Código impõe, Prompt sugere | Auth e escopo por tenant são enforced em código (views + bridge), nunca no prompt | respeita |
| Multi-tenancy | Agent Cards e Connectors são escopados por tenant via FK | respeita |
| Vault para segredos | Credenciais A2A (API Key, Bearer) armazenadas via McpCredentialService | respeita |
| Auditoria | A2aDelegationLog registra toda operação A2A com timestamp/ator/resultado | respeita |
| App dedicada por responsabilidade | `a2a_hub/` separada de `mcp_hub/` (agent↔agent vs agent↔tool) | respeita |

## 3. Decisões técnicas

| ID | Decisão | Justificativa | Alternativas descartadas | Confidência |
|----|---------|----------------|----------|-------------|
| D-01 | Usar `a2a-sdk` v1.1.2 como dependência oficial | SDK Google-backed, 15.7M downloads/mês, funcional para discovery + send + get | Implementar JSON-RPC do zero (muito trabalho), usar `requests` manual (frágil) | 🟢 |
| D-02 | Models espelham padrão McpHub: UUID PK, tenant FK PROTECT, department FK PROTECT | Consistência com projeto, prevenção de cascade delete | BigAutoField (menos portable), CASCADE (perde dados) | 🟢 |
| D-03 | A2aDelegationLog com BigAutoField PK + auto_now_add + indexes | Padrão McpActivationLog, performance em consultas | UUID PK (desnecessário para logs), sem index (lento) | 🟢 |
| D-04 | Agent Cards: suporte a externas (URL fetch) + locais (form manual) | Flexibilidade: funciona sem ecossistema externo | Apenas externas (risco de vazio), apenas locais (sem discovery) | 🟢 |
| D-05 | Auth no MVP: API Key + Bearer via Vault | 90% dos casos de uso PME, padronizado com MCP Hub | OAuth2 (complexo demais para MVP), mTLS (infra pesada) | 🟢 |
| D-06 | Bridge com `time.monotonic()` + structured logging | Padrão bridge.py, observabilidade imediata | Sem logging (invisível), logging manual (inconsistente) | 🟢 |
| D-07 | Cross-tenant: não no MVP, futuro com modelo de convite | Segurança > conveniência, MVP simplificado | Cross-tenant imediato (risco de vazamento) | 🟢 |
| D-08 | SSE streaming: fora do MVP, request/response apenas | Casos de uso PME não justificam real-time | Streaming imediato (complexidade desnecessária) | 🟢 |

## 4. Premissas

| Premissa | Origem (`requirements.md` seção) | Risco se errada |
|----------|----------------------------------|-----------------|
| a2a-sdk v1.1.2 funciona no venv Django | RF-06 | Bridge não funciona; fallback: requests manual |
| Agent Cards locais são suficientes para MVP | RF-04 | Marketplace vazio; mitigação: adicionar mais cards manualmente |
| 15-25 Agent Cards públicas existem | Decisão 003-a2a-hub | Discovery externo retorna vazio; mitigação: cards locais |

## 5. Delta arquitetural

| Componente | Arquivo de origem no legado | Tipo de mudança | Resumo |
|------------|------------------------------|-----------------|--------|
| a2a_hub (novo) | `_reversa_sdd/architecture.md` | componente-novo | App marketplace + runtime para agent↔agent via A2A |
| mcp_hub | `_reversa_sdd/addenda/004-mcp-hub.md` | contrato-novo | Bridge A2A pode ser invocado como ferramenta pelo MCP Hub (futuro) |
| agent_runtime | `_reversa_sdd/sdd/agent-runtime.md` | contrato-novo | A2A será tool node no grafo (futuro) |
| ferramentas | `_reversa_sdd/sdd/tools-mcp.md` | componente-afetado | A2A é extensão do barramento para agent↔agent |

## 6. Delta no modelo de dados

- 3 models novos: A2aAgentCard, A2aConnector, A2aDelegationLog
- Migration 0001_initial do a2a_hub
- Detalhe completo em: `_reversa_forward/006-a2a-hub/data-delta.md`

## 7. Delta de contratos externos

| Contrato | Tipo | Arquivo de detalhe |
|----------|------|--------------------|
| A2A Protocol v1.0 JSON-RPC | HTTP | `_reversa_forward/006-a2a-hub/interfaces/a2a-protocol.md` |

## 8. Plano de migração

1. Criar app `a2a_hub/` com models
2. Rodar `makemigrations` + `migrate`
3. Registrar em `INSTALLED_APPS` e `urls.py`
4. Criar views + templates + URLs
5. Criar bridge com a2a-sdk
6. Adicionar sidebar link
7. Rodar testes
8. Seed de Agent Cards de exemplo

## 9. Riscos e mitigações

| Risco | Impacto | Probabilidade | Mitigação |
|-------|---------|---------------|-----------|
| a2a-sdk incompatível com Django |
 confirmação | Verificar antes de codar; fallback: httpx direto |
| Agent Cards públicas insuficientes | Médio | Baixo | Cards locais garantem marketplace funcional |
| Protocolo A2A quebra entre versões | Alto | Baixo | Adapter pattern isola mudanças |
| Vault não suporta auth A2A nativamente | Baixo | Baixo | Extender McpCredentialService com novos tipos |

## 10. Critério de pronto

- [ ] Todas as ações do `actions.md` marcadas `[X]`
- [ ] `regression-watch.md` gerado
- [ ] Testes: models, views, services, bridge passando
- [ ] Sidebar link funcional
- [ ] Audit log registrando delegações

## 11. Histórico de alterações

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-08-22 | Versão inicial gerada por `/reversa-plan` | reversa |
