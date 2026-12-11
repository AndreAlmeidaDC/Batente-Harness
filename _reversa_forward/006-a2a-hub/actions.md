# Ações — 006-a2a-hub (Capítulo 07 / Feedback público)

## Resumo

- Total de ações: 10
- Total de ações paralelizáveis: 1 (T010 testes)
- Maior cadeia de dependência: T001 → T002 → T003 → T004 → T005 → T010 (5 níveis)

## Fase 0 — Modelo e observabilidade

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T001 | Modelo `A2aTask` + enum `TaskState` alinhado com v1.0.1 | — | ❌ | `a2a_hub/models.py` | 🟢 | [X] |
| T002 | Log com estados `input_required|auth_required|rejected|unsupported` + tenant | T001 | ❌ | `a2a_hub/models.py` | 🟢 | [X] |

## Fase 1 — Fluxos interrompidos

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T003 | `INPUT_REQUIRED` → cria `ApprovalRequest`/Inbox com `taskId` | T001 | ❌ | `a2a_hub/services/bridge.py` | 🟡 | [X] |
| T004 | `AUTH_REQUIRED` → `A2aCredentialRequest` no Vault, uso único | T001 | ❌ | `a2a_hub/services/bridge.py` | 🟡 | [X] |
| T005 | Timeout → `CancelTask` + log | T001 | ❌ | `a2a_hub/services/bridge.py` | 🟢 | [X] |

## Fase 2 — Card assinado, estendido e tenant

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T006 | Card público `/.well-known/agent-card.json` com `signatures` JWS/JCS | T001 | ❌ | `a2a_hub/views.py` | 🟡 | [X] |
| T007 | `GetExtendedAgentCard` autenticado com `-32004`/`-32007` | T006 | ❌ | `a2a_hub/views.py` | 🟡 | [X] |
| T008 | Cliente envia `tenant` e valida match com `AgentInterface.tenant` | T001 | ❌ | `a2a_hub/services/bridge.py` | 🟢 | [X] |

## Fase 3 — Validação e confiança

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T009 | Schema Pydantic do card + verificação JWS + sanitização de prompt | T006 | ❌ | `a2a_hub/views.py` | 🟡 | [X] |
| T010 | Testes de aceitação (10 casos) | T001-T009 | [//] | `a2a_hub/tests/test_a2a_v101.py` | 🟢 | [X] |
