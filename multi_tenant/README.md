# multi_tenant

> Fundacao do sistema multi-tenant: tenants, departamentos, funcionarios e niveis de governanca.

**Conecta com:** todos os outros apps (isolamento de dados por tenant)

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

Departamento dentro de um tenant.

| Campo | Tipo | Descricao |
|-------|------|-----------|
| `tenant` | FK -> Tenant | Tenant pai |
| `name` | CharField | Nome do departamento |
| `supervisor_agent` | FK -> AgentTemplate | Agente supervisor (opcional) |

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

Manager que impoe isolamento de tenant em todas as queries.

```python
# Exemplo: sempre filtrado por tenant
Tenant.objects.filter(name="Empresa X")
```

---

## Relacionamentos

```
Tenant 1──N Department
Department 1──N Employee
Employee 1──1 User (Django auth)
Employee N──1 GovernanceLevel (nullable)
Department N──1 AgentTemplate (supervisor_agent, nullable)
```

---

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
