# Interface: A2A Protocol v1.0 JSON-RPC

> Identificador: `006-a2a-hub`
> Data: `2026-08-22`

## Transporte

- HTTP(S) com Content-Type: `application/json`
- Method names: PascalCase (v1.0)
- Headers: `A2A-Version: 1.0`

## Operações (MVP)

### Discovery

```
GET <endpoint>/.well-known/agent-card.json
→ 200: AgentCard JSON
→ 404: Card não encontrado
```

### SendMessage

```json
POST <endpoint>
{
  "jsonrpc": "2.0",
  "id": "<uuid>",
  "method": "SendMessage",
  "params": {
    "message": {
      "role": "ROLE_USER",
      "parts": [{"text": "..."}]
    },
    "configuration": {
      "return_immediately": true
    }
  }
}
```

Response:
```json
{
  "jsonrpc": "2.0",
  "id": "<uuid>",
  "result": {
    "task": {
      "id": "<task-uuid>",
      "status": {"state": "TASK_STATE_COMPLETED"}
    }
  }
}
```

### GetTask

```json
GET <endpoint>/tasks/<task-id>
→ 200: Task JSON com status e artifacts
```

### CancelTask

```json
POST <endpoint>/tasks/<task-id>:cancel
→ 200: Task com state CANCELED
```

## Auth

- API Key: header `X-API-Key: <key>`
- Bearer: header `Authorization: Bearer <token>`
- Credenciais via Vault (McpCredentialService)

## Erros

| Código HTTP | Significado |
|-------------|-------------|
| 200 | Sucesso |
| 401 | Não autenticado |
| 403 | Não autorizado |
| 404 | Agent/Card/Task não encontrado |
| 408 | Timeout |
| 500 | Erro interno do agente |

## Idempotência

- SendMessage: não idempotente (cria task nova)
- GetTask: idempotente (leitura)
- CancelTask: idempotente (best-effort)

## Timeouts

- Discovery: 5s
- SendMessage: 30s (síncrono) ou retorna task em WORKING
- GetTask: 5s
