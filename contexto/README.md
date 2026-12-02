# contexto

> Pipeline de contexto em 5 camadas com compactacao automatica. Isolamento por tenant/agente.

**Conecta com:** agente_runtime (sessions, AgentTemplate)

**Segurança e governança:**
- Contexto montado por agent template com isolamento de tenant
- Compactação (truncate/prune/summarize) respeita limites de tenant
- RAG Context (camada 4) isolado por namespace (empresa/departamento/agente)

---

## Primeiro usuário / super admin

O super admin é o primeiro usuário com acesso total ao ambiente e habilita o pipeline de contexto e compactação.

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

## Modelos

### ContextProfile

Contexto montado e cacheado por agent template.

| Campo | Tipo | Descricao |
|-------|------|-----------|
| `agent_template` | FK -> AgentTemplate | Agente |
| `provider` | CharField | Provedor LLM |
| `stable_hash` | CharField | Hash do contexto estavel |
| `last_mount_ms` | PositiveInt | Tempo do ultimo mount |

### CompactionEvent

Registro de compactacao aplicada a uma sessao.

| Campo | Tipo | Descricao |
|-------|------|-----------|
| `session` | FK -> AgentSession | Sessao |
| `level` | Choice | truncate / prune / summarize |
| `reason` | TextField | Motivo |
| `tokens_saved` | PositiveInt | Tokens economizados |

---

## 5 Camadas do Pipeline

```
┌─────────────────────────────────────┐
│  1. Persona Prompt                  │  persona do agente
├─────────────────────────────────────┤
│  2. Skills Compiladas               │  habilidades ativas
├─────────────────────────────────────┤
│  3. Tools Disponiveis               │  MCP + REST + deterministicas
├─────────────────────────────────────┤
│  4. RAG Context                     │  recuperacao de conhecimento
├─────────────────────────────────────┤
│  5. Historico da Sessao             │  turnos anteriores
└─────────────────────────────────────┘
        │
        ▼
   Compactacao (se ultrapassar limite)
   ├── truncate: corta turnos antigos
   ├── prune: remove informacao irrelevante
   └── summarize: resume com LLM
```

---

## Conexao com o Harness

| App | Dependencia |
|-----|------------|
| agente_runtime | Session -> CompactionEvent, AgentTemplate -> ContextProfile |
| rag | RAG Context (camada 4) |
| skills | Skills Compiladas (camada 2) |
| ferramentas | Tools Disponiveis (camada 3) |

---

## Testes

```powershell
uv run python -m pytest contexto/tests/ -v
```
