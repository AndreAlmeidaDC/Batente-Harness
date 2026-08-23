# Investigation: A2A Hub

> Identificador: `006-a2a-hub`
> Data: `2026-08-22`

## a2a-sdk Python

- **Pacote:** `a2a-sdk` (PyPI)
- **Versão:** 1.1.2 (Jul 2026)
- **Downloads:** 15.7M/mês
- **GitHub:** a2aproject/a2a-python (2.1k stars)
- **License:** Apache 2.0
- **Python:** 3.10+
- **Extras relevantes:** `pip install a2a-sdk` (core), `a2a-sdk[http-server]` (FastAPI/Starlette)
- **Classes-chave:**
  - Client: `A2ACardResolver`, `ClientFactory`, `ClientConfig`
  - Types: `AgentCard`, `AgentSkill`, `Task`, `Message`, `Part`, `SendMessageRequest`, `GetTaskRequest`
  - Server: `A2AStarletteApplication`, `DefaultRequestHandler`, `InMemoryTaskStore`

## A2A Protocol v1.0

- **Transport:** JSON-RPC 2.0 sobre HTTP(S)
- **Method names:** PascalCase (SendMessage, GetTask, ListTasks, CancelTask)
- **Discovery:** `/.well-known/agent-card.json`
- **Task states:** SUBMITTED → WORKING → COMPLETED/FAILED/CANCELED/INPUT_REQUIRED/AUTH_REQUIRED
- **Security:** 5 métodos (API Key, HTTP Auth, OAuth2, OIDC, mTLS)
- **Protobuf:** `specification/a2a.proto` no repo a2aproject/A2A

## Agent Cards públicas

- **a2aregistry.org:** ~15-25 verified agents (comunidade)
- **Sem registry oficial centralizado**
- **Suporte a cards locais:** admin cria via UI (nosso MVP)

## Padrões do projeto a replicar

- `mcp_hub/models.py`: UUID PK, tenant/department FK, health_status, audit log
- `mcp_hub/views.py`: @requerir_supervisor, departamento_do(), audit logging
- `mcp_hub/services/bridge.py`: structured logging, time.monotonic(), _unwrap_exc()
- `mcp_hub/forms.py`: ModelForm + PasswordInput para secrets
- `mcp_hub/urls.py`: app_name namespace, UUID params, action sub-paths

## Fontes

- https://github.com/a2aproject/A2A
- https://github.com/a2aproject/a2a-python
- https://pypi.org/project/a2a-sdk/
- https://github.com/a2aproject/a2a-samples
- https://a2aregistry.org
