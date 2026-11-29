# TRACE: 008-alta-coesao-baixo-acoplamento | Testes do seed demo: guardas de produção e isolamento de tenant (T104). | sha256:afc82e78
"""Testes do seed demo: guardas de produção e isolamento de tenant (T104).

Cobrem o critério "seed não contém segredos ou estado de outro tenant":
recusa em produção, aborto em tenant alheio, idempotência e ausência de
chaves BYOK no seed.
"""

import pytest
from django.contrib.auth.models import User
from django.core.management import CommandError, call_command

from agente_runtime.models import AgentSession, AgentTemplate
from billing_byok.models import TenantByokConfig
from multi_tenant.models import Department, Employee, Tenant


@pytest.mark.django_db
def test_guarda_producao_recusa_seed_sem_gravar(settings):
    """Perfil de produção recusa o seed antes de criar qualquer dado.

    O sinal é o módulo de settings, não `DEBUG`: o pytest-django força
    `DEBUG=False` na sessão inteira (ver harness_base_pme/ambiente.py).
    """
    settings.SETTINGS_MODULE = "harness_base_pme.settings.prod"
    with pytest.raises(CommandError, match="desenvolvimento"):
        call_command("seed_demo")
    assert not User.objects.filter(username="demo").exists()
    assert not Tenant.objects.filter(name="Empresa Demo").exists()


@pytest.mark.django_db
def test_aborta_quando_tenant_pertence_a_terceiros():
    """Tenant homônimo com funcionários alheios aborta sem gravar nada."""
    tenant = Tenant.objects.create(name="Empresa Demo")
    dep_alheio = Department.objects.create(tenant=tenant, name="Diretoria")
    alheio = User.objects.create(username="ceo_alheio")
    Employee.objects.create(user=alheio, department=dep_alheio)

    with pytest.raises(CommandError, match="terceiros"):
        call_command("seed_demo")

    assert not Department.objects.filter(tenant=tenant, name="Financeiro").exists()
    assert not User.objects.filter(username="demo").exists()


@pytest.mark.django_db
def test_seed_e_idempotente_e_nao_cria_segredos():
    """Reexecuções não duplicam dados e o seed não grava chaves BYOK."""
    call_command("seed_demo")
    call_command("seed_demo")

    assert Tenant.objects.filter(name="Empresa Demo").count() == 1
    demo = User.objects.get(username="demo")
    assert demo.check_password("admin123")

    emp = Employee.objects.get(user=demo)
    tenant = emp.department.tenant
    assert AgentTemplate.objects.filter(department__tenant=tenant).count() == 1
    assert AgentSession.objects.filter(employee=emp).count() == 1

    cfg = TenantByokConfig.objects.get(tenant=tenant)
    assert cfg.byok_api_key_vault_ref == ""
    assert cfg.platform_api_key_vault_ref == ""
    assert cfg.plan.name == "open-source"
