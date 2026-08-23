# Requirements: A2A Hub

> Identificador: `006-a2a-hub`
> Data: `2026-08-22`
> Pasta da extração reversa: `_reversa_sdd/`
> Confidência: 🟢 CONFIRMADO, 🟡 INFERIDO, 🔴 LACUNA / DÚVIDA

## 1. Resumo executivo

App `a2a_hub/` para protocolo Agent-to-Agent (A2A) — marketplace e runtime de conexões agent↔agent com plug-and-play, audit log, telemetry, observabilidade e segurança completa. Usa a2a-sdk oficial (v1.1.2) para discovery, delegação e monitoramento de tarefas entre agentes. Segue padrões provados do MCP Hub (models, views, bridge, Vault, audit). Entrega MVP com JSON-RPC 2.0, Agent Cards locais/externas, autenticação via Vault e structured logging.

## 2. Contexto a partir do legado

| Fonte | Trecho relevante | Confidência |
|-------|------------------|-------------|
| `_reversa_sdd/addenda/004-mcp-hub.md` | Padrão de app separada: marketplace vs runtime. Models UUID PK, Vault, health check, toggle, audit log | 🟢 |
| `_reversa_sdd/sdd/tools-mcp.md` | Barramento de ferramentas — A2A estende para agent↔agent | 🟢 |
| `_reversa_sdd/sdd/agent-runtime.md` | Loop cognitivo com sessões, turnos, custo — A2A se integra futuramente | 🟢 |
| `_reversa_sdd/prd.md` | "Barramento de ferramentas" como componente MVP — A2A é extensão natural | 🟢 |
| `mcp_hub/models.py` | McpPreset, McpServerConnector, McpActivationLog — padrão a espelhar | 🟢 |
| `mcp_hub/services/bridge.py` | Logging pattern `[tag] function STATUS \| key=value` com `time.monotonic()` | 🟢 |
| `ferramentas/models.py` | RestToolConfig (auth_type, headers) — pattern de tool REST | 🟢 |
| `interface_no_code/permissoes_ui.py` | @requerir_supervisor, departamento_do() — usar em views | 🟢 |
| A2A Protocol v1.0 (protobuf) | JSON-RPC 2.0, AgentCard, Task lifecycle, 5 security schemes | 🟢 |
| a2a-sdk v1.1.2 | Client funcional: discovery, SendMessage, GetTask, SSE. 15.7M downloads/mês | 🟢 |

## 3. Personas e cenários de uso

| Persona | Objetivo | Cenário-chave |
|---------|----------|---------------|
| Supervisor de departamento | Conectar agentes do seu departamento a agentes de outros departamentos/tenants | "Preciso que o agente de vendas do meu depto consulte crédito no agente financeiro do depto Financeiro" |
| Super Admin | Visibilidade e auditoria sobre todas as interações agent↔agent | "Quero ver todas as delegações A2A que ocorreram hoje, por departamento, com latência e resultado" |
| Funcionário não técnico | Delegar tarefa de um agente para outro sem entender protocolo | "Meu agente precisa de uma informação que outro agente tem — ele delega automaticamente" |

## 4. Regras de negócio novas ou alteradas

1. **RN-01:** Agentes podem delegar tarefas para outros agentes via protocolo A2A (JSON-RPC 2.0). Cada delegação é uma Task com lifecycle (SUBMITTED → WORKING → COMPLETED/FAILED). 🟢
   - Origem: A2A Protocol v1.0 spec
   - Tipo: nova

2. **RN-02:** Agent Cards são o mecanismo de discovery. Podem ser externas (fetch via `/.well-known/agent-card.json`) ou locais (criadas pelo admin via UI). Cards externas são cacheadas com TTL. 🟢
   - Origem: A2A Protocol v1.0 spec + decisão 003-a2a-hub
   - Tipo: nova

3. **RN-03:** Toda delegação A2A gera registro em audit log com: timestamp, ator (employee), agente origem, agente destino, operação (SendMessage/GetTask/CancelTask), resultado (ok/erro), latência_ms, payload resumido. 🟢
   - Origem: Padrão McpActivationLog + decisão 003-a2a-hub
   - Tipo: nova

4. **RN-04:** Conexões A2A são escopadas por tenant no MVP. Cross-tenant será Fase futura com modelo de convite e permissão explícita. 🟡
   - Origem: Padrão multi-tenant do projeto
   - Tipo: nova

5. **RN-05:** Credenciais de autenticação entre agentes são armazenadas no Vault (mesmo pattern do MCP Hub). Suporta API Key e Bearer Token no MVP. 🟢
   - Origem: Padrão McpCredentialService + a2a-sdk auth interceptors
   - Tipo: nova

## 5. Requisitos Funcionais

| ID | Requisito | Prioridade | Critério de aceite | Confidência |
|----|-----------|------------|--------------------|-------------|
| RF-01 | App `a2a_hub/` com models: A2aAgentCard, A2aConnector, A2aDelegationLog | Must | Models criados, migration aplicada, admin registrado | 🟢 |
| RF-02 | CRUD de Agent Cards via UI: criar (URL externa ou manual), listar, editar, ativar/desativar | Must | Supervisor consegue registrar card via form, ver na lista, toggle | 🟢 |
| RF-03 | Discovery automático: fetch Agent Card de URL externa via a2a-sdk A2ACardResolver | Must | Dada URL válida, card é buscado, validado e salvo | 🟢 |
| RF-04 | Agent Cards locais: admin cria card manualmente (nome, descrição, skills, URL, auth) | Must | Form permite criar card sem URL externa | 🟢 |
| RF-05 | Connector A2A: ativar delegação entre dois agentes (origem → destino) com auth config | Must | Supervisor seleciona agente origem + destino, configura auth, ativa | 🟢 |
| RF-06 | Bridge A2A: serviço de delegação usando a2a-sdk (SendMessage, GetTask, CancelTask) | Must | `delegar_tarefa()` envia JSON-RPC, retorna resultado | 🟢 |
| RF-07 | Audit log completo: toda operação A2A registra A2aDelegationLog | Must | Após delegação, log consultável com timestamp/ator/operação/resultado/latência | 🟢 |
| RF-08 | Toggle on/off: ativar/desativar conexão A2A sem deletar | Must | Botão toggle muda status, agente fica indisponível para delegação | 🟢 |
| RF-09 | Health check: verificar se agente destino está respondendo | Must | Botão "Testar" faz GetTask ou health ping, mostra status | 🟡 |
| RF-10 | Structured logging: todas as chamadas A2A logadas com tenant_id, agent_id, operation, duration_ms, status | Must | Logs consultáveis via console/ARQ | 🟢 |
| RF-11 | Sidebar link: "A2A Hub" na sidebar entre MCP Hub e Ferramentas | Must | Link visível para supervisors, resolve URL correta | 🟢 |
| RF-12 | Validação de Agent Card: schema validation antes de salvar | Must | Card inválido é rejeitado com mensagem de erro amigável | 🟡 |
| RF-13 | Telemetry: latência média, taxa de sucesso, total de delegações por período | Should | Dashboard com métricas básicas (pode ser tabela na lista) | 🟡 |
| RF-14 | Copilot LLM: identificar agentes via linguagem natural | Could | Fase 2: input natural → filtra skills/tags → top 3 matches. MVP: busca keyword | 🟡 |
| RF-15 | SSE streaming: atualizações real-time de tarefas | Could | Fase futura. MVP: request/response apenas | 🟡 |

## 6. Requisitos Não Funcionais

| Tipo | Requisito | Evidência ou justificativa | Confidência |
|------|-----------|----------------------------|-------------|
| Desempenho | Delegação A2A completa em <5s (latência de rede excluída) | Padrão MCP Hub: bridge <3s | 🟡 |
| Segurança | Credenciais armazenadas no Vault, nunca em texto plano | Padrão McpCredentialService | 🟢 |
| Segurança | Agent Cards externas sanitizadas antes de usar em prompts (anti-prompt injection) | A2A samples README: "treat as untrusted input" | 🟢 |
| Segurança | Escopo por tenant: agente A não vê cards de tenant B sem permissão | Padrão multi-tenant | 🟢 |
| Observabilidade | Structured logging com tenant_id, agent_id, operation, duration_ms, status | Padrão bridge.py | 🟢 |
| Observabilidade | Audit log com retenção configurável (padrão: 90 dias) | LGPD + padrão McpActivationLog | 🟡 |
| Confiabilidade | Retry automático com backoff em falha de rede (máx 2 tentativas) | Padrão bridge.py | 🟡 |
| Usabilidade | UI seguindo padrão Tailwind do MCP Hub (consistência visual) | Padrão existente | 🟢 |

## 7. Critérios de Aceitação

```gherkin
Cenário: Registrar agente A2A via URL externa
  Dado um supervisor logado no departamento "Vendas"
  Quando ele informa a URL "https://agente-financeiro.example.com/.well-known/agent-card.json"
  Então o sistema busca a Agent Card, valida o schema e salva com status "ativo"
  E o agente aparece na lista de agentes A2A do departamento

Cenário: Registrar agente A2A manualmente (card local)
  Dado um supervisor logado
  Quando ele preenche nome "Agente de Crédito", descrição, skills, URL de endpoint e auth type "api_key"
  Então o card é salvo como "local" com status "ativo"
  E o agente fica disponível para delegação

Cenário: Delegar tarefa via A2A
  Dado um agente origem "Vendas" conectado a um agente destino "Crédito"
  Quando o agente origem delega uma tarefa "Consultar limite de crédito do cliente X"
  Então o sistema envia JSON-RPC SendMessage via a2a-sdk
  E recebe resposta com Task status
  E registra A2aDelegationLog com timestamp, ator, operação, resultado, latência_ms

Cenário: Audit log consultável
  Dado que ocorreram 5 delegações A2A hoje
  Quando o super admin acessa o painel de auditoria A2A
  Então ele vê as 5 entradas com timestamp, departamentos, agentes, operações, resultados

Cenário: Conexão com agente indisponível
  Dado um agente destino que está offline
  Quando o agente origem tenta delegar
  Então o sistema registra erro em A2aDelegationLog com status "failed"
  E retorna mensagem de erro amigável ao usuário

Cenário: Toggle desativar agente
  Dado um agente A2A ativo
  Quando o supervisor clica "Desativar"
  Então o agente fica indisponível para novas delegações
  E delegações em andamento são concluídas (não canceladas)
```

## 8. Prioridade MoSCoW

| Item | MoSCoW | Justificativa |
|------|--------|---------------|
| RF-01 a RF-08 | Must | Core do MVP — sem isso não há A2A Hub funcional |
| RF-09 (health check) | Should | Melhora UX mas não bloqueia delegação |
| RF-10 (structured logging) | Must | Observabilidade é requisito do usuário |
| RF-11 (sidebar) | Must | Navegação básica |
| RF-12 (validação schema) | Should | Segurança mas pode ser hard-coded no MVP |
| RF-13 (telemetry) | Should | Valor agregado, pode vir depois |
| RF-14 (copilot) | Could | Fase 2 |
| RF-15 (streaming) | Could | Fase futura |
| RNF desempenho | Should | Importante mas não bloqueante no MVP |
| RNF segurança | Must | LGPD + padrão do projeto |
| RNF observabilidade | Must | Exigência explícita do usuário |

## 9. Esclarecimentos

| # | Dúvida | Resolução | Decisor |
|---|--------|-----------|---------|
| D1 | RF-14: Escopo do copilot LLM | **Adiado para Fase 2.** MVP usa busca keyword. Copilot será: input natiral → a2a-sdk filtra Agent Cards por skills/tags → exibe top 3 matches. Requer LLM disponível (BYOK/plataforma). Sem LLM, busca keyword pura. | Arbiter |
| D2 | RF-15: SSE streaming | **Fora do MVP.** Nenhum caso de uso PME justifica streaming real-time no MVP. Delegação é request/response. Streaming será Fase futura quando houver workflow multi-step com atualizações intermediárias. | Challenger |
| D3 | RN-04: Cross-tenant | **Não no MVP.** Agentes só se conectam dentro do mesmo tenant. Cross-tenant será Fase futura com modelo de "convite" (tenant A convida agente de tenant B, com permissão explícita e audit log separado). | Arbiter |

## 10. Lacunas

Todas resolvidas. Nenhuma [DÚVIDA] pendente.

## 11. Histórico de alterações

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-08-22 | Versão inicial gerada por `/reversa-requirements` | reversa |
| 2026-08-22 | Dúvidas D1-D3 resolvidas pelo Ideation Team | reversa-clarify |
