# permissoes

> Seguranca zero-trust: sandbox, RBAC, eventos de seguranca e auditoria.

**Conecta com:** agente_runtime (sessions), multi_tenant (GovernanceLevel)

---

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
