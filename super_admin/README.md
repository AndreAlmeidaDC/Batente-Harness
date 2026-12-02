# super_admin

> Portal de gerenciamento de tenants e super users para administradores da plataforma. Onboarding e gestão de tenants.

**Conecta com:** multi_tenant (Tenant), billing_byok (BillingPlan)

**Segurança e governança:**
- Acesso restrito a super users
- Gerenciamento de planos e faturas por tenant
- Monitoramento de uso de tokens
- Onboarding com checklist de primeiros passos

---

## Primeiro usuário / super admin

Antes de usar o portal, crie o primeiro super admin pelo Django (só depois dele você cria tenants e outros super users aqui).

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

> **Versão 1 — Divulgação (tudo completo):** em produção (`DEBUG=False`) use `DJANGO_SECRET_KEY` real, PostgreSQL, `ALLOWED_HOSTS` sem curingas e `VAULT_MODE=hashicorp`. O super admin acessa `/admin/` e `/super-admin/`; de `/super-admin/super-users/novo/` você cria outros super users e atribui tenants.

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
