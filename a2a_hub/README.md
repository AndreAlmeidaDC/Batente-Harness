# a2a_hub

> Protocolo Agent-to-Agent (A2A): identidade, conexao e delegacao entre agentes. Isolamento por tenant.

**Conecta com:** agente_runtime (sessions), multi_tenant (Tenant, Department)

**Segurança e governança:**
- A2aDelegationLog registra todas as operações (SendMessage, GetTask, CancelTask)
- Isolamento por tenant em AgentCard e Connector
- Autenticação por API key ou Bearer token
- Health check de conectores externos

---

## Primeiro usuário / super admin

O super admin é o primeiro usuário com acesso total ao ambiente e habilita a delegação e comunicação entre agentes (A2A).

```bash
# dev / local
uv run python manage.py migrate
uv run python manage.py createsuperuser

# modo full / produção (Docker)
docker compose up -d postgres
docker compose run --rm migrate
docker compose run --rm app python manage.py createsuperuser
docker compose up -d app celery celery-beat
```

> **Versão 1 — Divulgação (tudo completo):** em produção (`DEBUG=False`) use `DJANGO_SECRET_KEY` real, PostgreSQL, `ALLOWED_HOSTS` sem curingas e `VAULT_MODE=hashicorp`. O super admin acessa `/admin/` e `/super-admin/`.

## Visao Geral

```
┌─────────────────────────────────────────────────────────┐
│                    A2A Hub                                │
│           (Agent-to-Agent Protocol)                      │
├─────────────────────────────────────────────────────────┤
│                                                          │
│  ┌──────────────┐     ┌──────────────┐                  │
│  │  AgentCard   │────▶│  Connector   │                  │
│  │  (identidade)│     │  (conexao)   │                  │
│  └──────────────┘     └──────┬───────┘                  │
│                              │                           │
│                              ▼                           │
│                    ┌──────────────────┐                  │
│                    │  DelegationLog   │                  │
│                    │  (rastreabilidade)│                  │
│                    └──────────────────┘                  │
└─────────────────────────────────────────────────────────┘
```

---

## Modelos

### A2aAgentCard

Cartao de identidade do agente (Agent Card).

| Campo | Tipo | Descricao |
|-------|------|-----------|
| `tenant` | FK -> Tenant | Tenant |
| `department` | FK -> Department | Departamento |
| `nome` | CharField | Nome do agente |
| `descricao` | TextField | Descricao |
| `card_url` | URLField | URL well-known |
| `card_type` | Choice | externa / local |
| `endpoint_url` | URLField | Endpoint A2A |
| `auth_type` | Choice | none / api_key / bearer |
| `capabilities` | JSONField | Capacidades |
| `health_status` | Choice | unknown / healthy / error |
| `is_active` | BooleanField | Ativo |

### A2aConnector

Conexao ativa entre tenant e agente A2A.

| Campo | Tipo | Descricao |
|-------|------|-----------|
| `tenant` | FK -> Tenant | Tenant |
| `department` | FK -> Department | Departamento |
| `name` | CharField | Nome da conexao |
| `agent_card` | FK -> A2aAgentCard | Cartao do agente |
| `api_key_vault_ref` | CharField | Chave API |
| `is_active` | BooleanField | Ativo |

### A2aDelegationLog

Log de todas as operacoes A2A (delegacoes).

| Campo | Tipo | Descricao |
|-------|------|-----------|
| `employee` | FK -> Employee | Funcionario (nullable) |
| `connector` | FK -> A2aConnector | Conexao (nullable) |
| `agent_card` | FK -> A2aAgentCard | Cartao (nullable) |
| `operacao` | Choice | SendMessage / GetTask / CancelTask |
| `message_text` | TextField | Mensagem |
| `result_summary` | TextField | Resumo do resultado |
| `status` | Choice | ok / failed / timeout |
| `duration_ms` | PositiveInt | Duracao |

---

## Fluxo A2A

```
1. Agente local precisa de ajuda
        │
        ▼
2. Busca AgentCard (well-known URL)
        │
        ▼
3. Envia SendMessage via Connector
        │
        ▼
4. Agente remoto processa
        │
        ▼
5. Retorna resultado
        │
        ▼
6. DelegationLog registra
```

---

## Conexao com o Harness

| App | Dependencia |
|-----|------------|
| agente_runtime | Session pode invocar A2A |
| multi_tenant | Tenant/Department -> A2aAgentCard |
| interface_no_code | A2A Hub UI |

---

## Testes

```powershell
uv run python -m pytest a2a_hub/tests/ -v
```
