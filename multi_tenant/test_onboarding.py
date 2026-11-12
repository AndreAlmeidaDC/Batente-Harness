# TRACE: 008-alta-coesao-baixo-acoplamento | Onboarding interno e catálogo de planos (T180). | sha256:3ff8b665
"""Onboarding interno e catálogo de planos (T180).

Um ambiente novo precisa de dados mínimos válidos: catálogo de planos,
tenant com plano vinculado, departamento, administrador do tenant e um
nível de governança padrão. `provisionar_tenant` é a fonte única desse
invariante, usada pelo portal do super admin e pelo `seed_demo`.
"""

import pytest
from django.contrib.auth import get_user_model

from agente_runtime.models import AgentSession, AgentTemplate
from billing_byok.models import BillingPlan, TenantByokConfig
from billing_byok.services.planos import (
    CATALOGO_PADRAO,
    NOME_PLANO_PADRAO,
    garantir_planos_padrao,
    plano_padrao,
)
from multi_tenant.models import Department, Employee, GovernanceLevel, Tenant
from multi_tenant.onboarding import (
    NOME_NIVEL_PADRAO,
    PERMISSOES_NIVEL_PADRAO,
    provisionar_tenant,
)

User = get_user_model()


def _admin(username: str = "dono") -> User:
    return User.objects.create_user(username=username, password="senha-forte-123")


# ── Catálogo de planos ──────────────────────────────────────────────────
@pytest.mark.django_db
def test_catalogo_padrao_cria_os_planos():
    """Ambiente novo tem mais de um plano disponível para o tenant."""
    planos = garantir_planos_padrao()

    assert set(planos) == {p.name for p in CATALOGO_PADRAO}
    assert BillingPlan.objects.count() == len(CATALOGO_PADRAO)


@pytest.mark.django_db
def test_catalogo_e_idempotente_e_nao_sobrescreve_preco():
    """Reexecutar não duplica nem apaga ajuste comercial já feito."""
    garantir_planos_padrao()
    plano = BillingPlan.objects.get(name=NOME_PLANO_PADRAO)
    plano.price_monthly = 149.00
    plano.save(update_fields=["price_monthly"])

    garantir_planos_padrao()

    assert BillingPlan.objects.count() == len(CATALOGO_PADRAO)
    plano.refresh_from_db()
    assert plano.price_monthly == 149.00


@pytest.mark.django_db
def test_planos_do_catalogo_tem_limites_coerentes():
    """Limites crescem por faixa e o padrão libera BYOK/MCP."""
    planos = {p.name: p for p in garantir_planos_padrao().values()}

    assert planos["Plano Starter"].max_departments < planos[NOME_PLANO_PADRAO].max_departments
    assert (
        planos[NOME_PLANO_PADRAO].max_agents_per_dept
        < planos["Plano Enterprise"].max_agents_per_dept
    )
    assert planos["Plano Starter"].allow_custom_llm_provider is False
    assert planos[NOME_PLANO_PADRAO].allow_custom_llm_provider is True


@pytest.mark.django_db
def test_plano_padrao_esta_no_catalogo():
    """O plano atribuído por padrão é um plano do catálogo."""
    assert plano_padrao().name == NOME_PLANO_PADRAO


# ── Provisionamento ─────────────────────────────────────────────────────
@pytest.mark.django_db
def test_tenant_nasce_completo():
    """Tenant, departamento, admin, plano e nível de governança de uma vez."""
    resultado = provisionar_tenant(nome="Acme Ltda", admin_usuario=_admin())

    assert resultado.tenant.active_plan_status == Tenant.ACTIVE
    assert resultado.departamento.tenant_id == resultado.tenant.id
    assert resultado.admin.is_tenant_admin is True
    assert resultado.admin.is_department_admin is True
    assert resultado.config.plan.name == NOME_PLANO_PADRAO
    assert resultado.nivel_padrao.tenant_id == resultado.tenant.id
    assert resultado.nivel_padrao.name == NOME_NIVEL_PADRAO


@pytest.mark.django_db
def test_nivel_padrao_nao_concede_gestao_nem_billing():
    """O nível inicial opera agentes; gente e billing ficam com o admin."""
    resultado = provisionar_tenant(nome="Acme Ltda", admin_usuario=_admin())
    nivel = resultado.nivel_padrao

    assert nivel.pode_criar_agentes is True
    assert nivel.pode_gerenciar_usuarios is False
    assert nivel.pode_gerenciar_billing is False
    assert nivel.pode_gerenciar_departamentos is False
    assert set(PERMISSOES_NIVEL_PADRAO) == {campo for campo, _, _ in GovernanceLevel.PERMISSOES}


@pytest.mark.django_db
def test_provisionamento_e_atomico():
    """Falha no meio não deixa tenant órfão no banco."""
    admin = _admin()

    with pytest.raises(ValueError):
        provisionar_tenant(nome="  ", admin_usuario=admin)

    assert not Tenant.objects.exists()
    assert not TenantByokConfig.objects.exists()
    assert not GovernanceLevel.objects.exists()


@pytest.mark.django_db
def test_nome_e_usuario_sao_obrigatorios():
    """Guardas de entrada com mensagem clara."""
    with pytest.raises(ValueError, match="nome do tenant"):
        provisionar_tenant(nome="   ", admin_usuario=_admin())

    with pytest.raises(ValueError, match="usuário administrador"):
        provisionar_tenant(nome="Acme Ltda", admin_usuario=None)


@pytest.mark.django_db
def test_plano_pode_ser_informado():
    """Quem provisiona com plano próprio (desconto, contrato) é respeitado."""
    enterprise = garantir_planos_padrao()["Plano Enterprise"]

    resultado = provisionar_tenant(nome="Acme Ltda", admin_usuario=_admin(), plano=enterprise)

    assert resultado.config.plan_id == enterprise.id


# ── Seed demo ───────────────────────────────────────────────────────────
@pytest.mark.django_db
def test_seed_demo_usa_o_invariante_comum():
    """O seed gera o mesmo mínimo do portal do super admin."""
    from django.core.management import call_command

    call_command("seed_demo")

    emp = Employee.objects.get(user__username="demo")
    assert emp.is_tenant_admin is True
    assert TenantByokConfig.objects.filter(tenant=emp.department.tenant).exists()
    assert GovernanceLevel.objects.filter(
        tenant=emp.department.tenant, name=NOME_NIVEL_PADRAO
    ).exists()
    assert BillingPlan.objects.count() == len(CATALOGO_PADRAO)


@pytest.mark.django_db
def test_seed_demo_cobre_tenant_pre_existente_do_mesmo_dono():
    """Reexecução sobre seed anterior não quebra e não duplica."""
    from django.core.management import call_command

    call_command("seed_demo")
    call_command("seed_demo")

    assert Tenant.objects.filter(name="Empresa Demo").count() == 1
    assert Employee.objects.filter(user__username="demo").count() == 1
    # Idempotente: o employee existe, então o seed reaproveita o departamento
    # do onboarding (não cria "Financeiro" nem um segundo Employee).
    deps = Department.objects.filter(tenant__name="Empresa Demo")
    assert deps.count() == 1
    demo = Employee.objects.get(user__username="demo")
    assert deps.first().id == demo.department_id
    assert (
        AgentTemplate.objects.filter(department=demo.department, name="Analista de Dados").count()
        == 1
    )
    assert AgentSession.objects.filter(employee=demo).count() == 1


# ── Portal do super admin ───────────────────────────────────────────────
@pytest.mark.django_db
def test_portal_cria_tenant_completo(client):
    """Criar tenant pela UI do super admin deixa o tenant operável."""
    superuser = User.objects.create_superuser("root", "root@exemplo.com", "senha-forte-123")
    client.force_login(superuser)

    resposta = client.post(
        "/super-admin/tenants/criar/",
        {
            "name": "Beta SA",
            "username": "dono_beta",
            "email": "dono@beta.com",
            "password": "senha-forte-123",
            "password2": "senha-forte-123",
            "nome_completo": "Dono da Beta",
        },
        follow=True,
    )

    assert resposta.status_code == 200
    tenant = Tenant.objects.get(name="Beta SA")
    assert TenantByokConfig.objects.filter(tenant=tenant).exists()
    assert GovernanceLevel.objects.filter(tenant=tenant).exists()
    admin = Employee.objects.get(user__username="dono_beta")
    assert admin.is_tenant_admin is True
    assert admin.department.name == "Geral"
    assert Department.objects.filter(tenant=tenant).count() == 1
