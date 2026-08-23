# Onboarding: Harness Base MVP

> Identificador: `001-harness-base-mvp`
> Data: `2026-08-19`
> Passo a passo para um humano testar a feature pela primeira vez.

## Pré-requisitos

🟡 Python 3.13, uv, PostgreSQL, Redis, Docker instalados e rodando.

## Passo a passo

1. 🟡 Clonar/criar o projeto Django `harness_base_pme` e rodar `uv sync` (cria o venv e instala dependências do `pyproject.toml`).
2. 🟡 Configurar `.env` (DATABASE_URL, REDIS_URL, DJANGO_SECRET_KEY, VAULT_MODE=mock).
3. 🟡 Rodar `uv run python manage.py migrate` para criar o schema.
4. 🟡 Criar um plano via shell (`BillingPlan`), ex.: Basic, Pro, Enterprise.
5. 🟡 Acessar `/admin`, criar um Tenant com super admin e um Department.
6. 🟡 Cadastrar um Employee (funcionário) no departamento.
7. 🟡 No designer no-code, criar um AgentTemplate com persona e salvar.
8. 🟡 Logar como o funcionário, abrir o chat e pedir uma tarefa simples.
9. 🟡 Observar a sessão executando (status RUNNING); se uma ação crítica surgir, ver o card no Inbox.
10. 🟡 Aprovar (ou Editar/Rejeitar) no Inbox.
11. 🟡 Ver o relatório final da sessão (passos, custo, decisões).
12. 🟡 No Billing Hub, conferir cotas e medidor de tokens.

## Critério de pronto manual

- 🟡 O funcionário não técnico completa o fluxo inteiro sem ajuda e entende o relatório.
- 🟡 Nenhum acesso cross-tenant possível (testar com 2 tenants).
- 🟡 Tenant PAST_DUE não inicia sessão.
- 🟡 Path traversal e comando fora da allowlist são bloqueados e auditados.