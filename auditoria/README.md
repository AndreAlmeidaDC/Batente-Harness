# auditoria

> Dashboard de auditoria, timeline, grafo de execucao e score de conformidade LGPD/PL 2338. Trilha de auditoria imutável.

**Conecta com:** agente_runtime (SessionStep, TraceEvent), permissoes (SecurityEvent)

**Segurança e governança:**
- Trilha de auditoria imutável (AgentTraceEvent não pode ser editado)
- Score de conformidade LGPD/PL 2338 (4 critérios, 25% cada)
- Export CSV e JSON para auditoria externa
- Retenção de auditoria: 90 dias completos + 180 dias total
- Eventos de segurança (SecurityEvent) imutáveis

---

## Primeiro usuário / super admin

O super admin é o primeiro usuário com acesso total ao ambiente e desbloqueia o dashboard de auditoria, timeline, grafo e score de conformidade.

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
