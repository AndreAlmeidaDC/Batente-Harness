# contexto

> Pipeline de contexto em 5 camadas com compactacao automatica.

**Conecta com:** agente_runtime (sessions, AgentTemplate)

---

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
