# auditoria

> Dashboard de auditoria, timeline, grafo de execucao e score de conformidade LGPD/PL 2338.

**Conecta com:** agente_runtime (SessionStep, TraceEvent), permissoes (SecurityEvent)

---

## Visao Geral

```
┌─────────────────────────────────────────────────────┐
│                Dashboard de Auditoria                │
├─────────────────────────────────────────────────────┤
│                                                      │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐          │
│  │Dashboard │  │ Timeline │  │  Grafo   │          │
│  │ (KPIs)   │  │ (events) │  │ (flow)   │          │
│  └──────────┘  └──────────┘  └──────────┘          │
│                                                      │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐          │
│  │  Score   │  │  CSV     │  │  JSON    │          │
│  │(conform.)│  │ Export   │  │ Export   │          │
│  └──────────┘  └──────────┘  └──────────┘          │
└─────────────────────────────────────────────────────┘
```

---

## Modelos

### SessionIO

Registro de entrada/saida por turno de sessao do agente.

| Campo | Tipo | Descricao |
|-------|------|-----------|
| `session` | FK -> AgentSession | Sessao |
| `turno` | PositiveInt | Turno |
| `papel` | Choice | input / output / intermediate / gate_input / gate_output |
| `conteudo` | TextField | Conteudo |
| `metadata` | JSONField | model, tokens, duration_ms, reasoning |

---

## Rotas

| Rota | Descricao |
|------|-----------|
| `/auditoria/` | Dashboard principal |
| `/auditoria/timeline/` | Timeline de eventos |
| `/auditoria/grafo/` | Grafo de execucao |
| `/auditoria/custo/` | Relatorio de custos |
| `/auditoria/csv/` | Export CSV |
| `/auditoria/json/` | Export JSON |

---

## Score de Conformidade

O score mede conformidade com LGPD e PL 2338/2023:

| Criterio | Peso |
|----------|------|
| Dados pessoais anonimizados | 25% |
| Retencao dentro do prazo | 25% |
| Aprovacao humana em acoes criticas | 25% |
| Auditoria completa (trilha) | 25% |

---

## Conexao com o Harness

| App | Dependencia |
|-----|------------|
| agente_runtime | SessionStep, AgentTraceEvent |
| permissoes | SecurityEvent |
| observabilidade | Metrics, compliance |
| multi_tenant | Tenant, Employee |

---

## Testes

```powershell
uv run python -m pytest auditoria/tests/ -v
```
