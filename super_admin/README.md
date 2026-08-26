# super_admin

> Portal de gerenciamento de tenants e super users para administradores da plataforma.

**Conecta com:** multi_tenant (Tenant), billing_byok (BillingPlan)

---

## Rotas

| Rota | Descricao |
|------|-----------|
| `/super-admin/` | Portal principal |
| `/super-admin/tenants/` | Lista de tenants |
| `/super-admin/tenants/<id>/` | Detalhe do tenant |
| `/super-admin/tenants/novo/` | Criar tenant |
| `/super-admin/super-users/` | Lista de super users |
| `/super-admin/super-users/novo/` | Criar super user |
| `/super-admin/reset-password/` | Reset de senha |

---

## Funcionalidades

### Gerenciamento de Tenants

- Criar/editar/desativar tenants
- Visualizar plano e faturas
- Monitorar uso de tokens
- Gerenciar departamentos

### Gerenciamento de Super Users

- Criar super users (acesso total)
- Reset de senhas
- Atribuir tenants

### Onboarding

- Checklist de primeiros passos
- Guia de configuracao
- Status de ativacao

---

## Conexao com o Harness

| App | Dependencia |
|-----|------------|
| multi_tenant | Tenant, Department, Employee |
| billing_byok | BillingPlan, Invoice, TenantByokConfig |

---

## Testes

```powershell
uv run python -m pytest super_admin/tests/ -v
```
