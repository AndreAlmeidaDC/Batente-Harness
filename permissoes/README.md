# permissoes

> Segurança zero-trust: sandbox, RBAC, eventos de segurança e auditoria. Isolamento de rede: sandbox em rede `backend` interna sem egress.

**Conecta com:** agente_runtime (sessions), multi_tenant (GovernanceLevel)

**Segurança e governança:**
- Sandbox destruída após sessão (limpeza de orfãos via Celery beat)
- Egress permitido apenas para domínios na allowlist (EGRESS_ALLOWED_DOMAINS)
- RBAC via GovernanceLevel (6 permissões booleanas)
- Eventos de segurança imutáveis (SecurityEvent)
- VAULT_MODE=mock bloqueado em produção

---

## Primeiro usuário / super admin

O super admin é o primeiro usuário com acesso total ao ambiente e habilita sandbox, RBAC e eventos de segurança.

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

### SecurityEvent

Evento de seguranca imutavel para auditoria.

| Campo | Tipo | Descricao |
|-------|------|-----------|
| `session` | FK -> AgentSession | Sessao (nullable) |
| `event_type` | Choice | path_traversal / comando_negado / egress_negado / sandbox_destruida / decisao_aprovacao |
| `action` | CharField | Acao |
| `reason` | TextField | Motivo |
| `severity` | CharField | Severidade |

### SandboxInstance

Instancia de sandbox provisionada para uma sessao.

| Campo | Tipo | Descricao |
|-------|------|-----------|
| `session` | FK -> AgentSession | Sessao |
| `provider` | CharField | Provedor (docker, etc.) |
| `instance_id` | CharField | ID da instancia |
| `status` | Choice | provisioned / destroyed |
| `provisioned_at` | DateTimeField | Criacao |
| `destroyed_at` | DateTimeField | Destruicao |

---

## Eventos de Seguranca

| Evento | Descricao |
|--------|-----------|
| `path_traversal` | Tentativa de acesso a caminho nao permitido |
| `comando_negado` | Comando bloqueado pelo sandbox |
| `egress_negado` | Acesso externo bloqueado |
| `sandbox_destruida` | Sandbox destruida apos sessao |
| `decisao_aprovacao` | Decisao de aprovacao registrada |

---

## RBAC (GovernanceLevel)

As permissoes sao controladas pelo `GovernanceLevel` do `multi_tenant`:

| Permissao | Escopo |
|-----------|--------|
| `pode_criar_agentes` | Wizard de criacao |
| `pode_gerenciar_departamentos` | CRUD departamentos |
| `pode_gerenciar_usuarios` | CRUD funcionarios |
| `pode_executar_rotinas` | Agendamentos |
| `pode_ver_auditoria` | Dashboard auditoria |
| `pode_gerenciar_billing` | Planos e faturas |

---

## Conexao com o Harness

| App | Dependencia |
|-----|------------|
| agente_runtime | Session -> SecurityEvent, SandboxInstance |
| multi_tenant | GovernanceLevel -> permissoes |
| verificacao | VerificationResult (artefatos) |
| auditoria | SecurityEvent no dashboard |

---

## Testes

```powershell
uv run python -m pytest permissoes/tests/ -v
```
