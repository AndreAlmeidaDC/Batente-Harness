# multi_tenant

> Fundacao do sistema multi-tenant: tenants, departamentos, funcionarios e niveis de governanca. Isolamento rígido de dados por tenant em todas as consultas.

**Conecta com:** todos os outros apps (isolamento de dados por tenant)

**Segurança e governança:**
- TenantScopedManager: toda query de negócio deve usar `.tenant()`, `.department()` ou `filter(tenant=...)` explícito
- Consulta sem escopo em regra de negócio é bug (INV-02)
- `.unscoped()` só com comentário de justificativa (cross-tenant deliberado)
- Níveis de governança com 6 permissões booleanas
- Isolamento por tenant em todas as tabelas (RagDocumento, RagChunk, RagQueryLog, etc.)

---

## Modelos

### Tenant

Empresa ou organizacao que opera seus proprios agentes.

| Campo | Tipo | Descricao |
|-------|------|-----------|
| `name` | CharField | Nome da empresa |
| `active_plan_status` | Choice | ACTIVE / PAST_DUE / SUSPENDED / CANCELED |
| `llm_cache_enabled` | BooleanField | Habilita cache de respostas LLM |

### Department

Departamento, filial ou matriz dentro de um tenant.

| Campo | Tipo | Descricao |
|-------|------|-----------|
| `tenant` | FK -> Tenant | Tenant pai |
| `name` | CharField | Nome do departamento |
| `kind` | Choice | `matriz` / `filial` / `departamento` |
| `matriz` | FK -> Department | Filial aponta para a matriz (mesmo tenant) |
| `supervisor_agent` | FK -> AgentTemplate | Agente supervisor (opcional) |

Constraint: filial exige `matriz`; matriz/departamento não podem ter `matriz`.

Papéis executáveis: `multi_tenant/papeis.py` (`papel_do`, `pode`, `departments_no_escopo`).

### Employee

Funcionario vinculado a um departamento. Faz ponte entre o Django User e o mundo multi-tenant.

| Campo | Tipo | Descricao |
|-------|------|-----------|
| `user` | OneToOne -> User | Usuario Django |
| `department` | FK -> Department | Departamento |
| `governance_level` | FK -> GovernanceLevel | Nivel de governanca (opcional) |
| `is_department_admin` | BooleanField | Admin do departamento |
| `is_tenant_admin` | BooleanField | Admin do tenant |

### GovernanceLevel

Nivel de governanca customizado com 6 permissoes booleanas.

| Permissao | Descricao |
|-----------|-----------|
| `pode_criar_agentes` | Pode criar agentes no wizard |
| `pode_gerenciar_departamentos` | Pode criar/editar departamentos |
| `pode_gerenciar_usuarios` | Pode criar/editar funcionarios |
| `pode_executar_rotinas` | Pode executar tarefas agendadas |
| `pode_ver_auditoria` | Pode acessar o dashboard de auditoria |
| `pode_gerenciar_billing` | Pode gerenciar planos e faturas |

---

## TenantScopedManager

Manager com **helpers** de escopo multi-tenant. **Não** filtra automático:
`Model.objects.all()` devolve todos os registros. Toda query de negócio
deve usar `.tenant(id)`, `.department(tenant_id, department_id)` ou
`filter(tenant=...)` explícito.

```python
# Correto (negócio)
Department.objects.tenant(tenant.id)
Department.objects.department(tenant.id, dept.id)
Department.objects.filter(tenant=tenant)

# Cross-tenant deliberado (super_admin, seeds) — justificar no ponto
Tenant.objects.unscoped().all()
```

Consulta sem escopo em regra de negócio é bug (INV-02). O escape
legítimo é `.unscoped()` com comentário de justificativa.

---

## Relacionamentos

```
Tenant 1──N Department
Department 1──N Department (filial -> matriz, self-FK)
Department 1──N Employee
Employee 1──1 User (Django auth)
Employee N──1 GovernanceLevel (nullable)
Department N──1 AgentTemplate (supervisor_agent, nullable)
```

---

## Primeiro usuário / super admin

O super admin é o primeiro usuário com acesso total ao ambiente e pode criar tenants, departamentos e funcionários.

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

> **Versão 1 — Divulgação (tudo completo):** em produção (`DEBUG=False`) use `DJANGO_SECRET_KEY` real, PostgreSQL, `ALLOWED_HOSTS` sem curingas e `VAULT_MODE=hashicorp`. O super admin acessa `/admin/` e `/super-admin/` para gerenciar tenants e super users.

## Conexao com o Harness

| App | Dependencia |
|-----|------------|
| billing_byok | Tenant -> TenantByokConfig, BillingPlan, Invoice |
| agente_runtime | Department -> AgentTemplate, Employee -> Sessions |
| skills | Tenant -> Skill, AgentSkill |
| ferramentas | Department -> McpServerConnector |
| rag | Tenant/Department -> RagDocumento |
| a2a_hub | Tenant -> A2aAgentCard, A2aConnector |
| interface_no_code | Employee -> ApprovalRequest |
| plugin | Tenant -> PluginTenantConfig |

---

## Testes

```powershell
uv run python -m pytest multi_tenant/tests/ -v
```
