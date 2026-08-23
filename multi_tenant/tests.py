"""Testes de isolamento multi-tenant do Harness Base PME."""

import pytest

from multi_tenant.models import Department, Tenant


@pytest.mark.django_db
def test_cross_tenant_nao_vaza_por_manager():
    """O manager de escopo deve isolar consultas entre tenants."""
    tenant_a = Tenant.objects.create(name="Empresa A")
    tenant_b = Tenant.objects.create(name="Empresa B")

    Department.objects.create(tenant=tenant_a, name="Financeiro A")
    Department.objects.create(tenant=tenant_b, name="Financeiro B")

    deps_a = list(Department.objects.tenant(tenant_a.id))
    deps_b = list(Department.objects.tenant(tenant_b.id))

    assert len(deps_a) == 1
    assert len(deps_b) == 1
    assert deps_a[0].tenant_id == tenant_a.id
    assert deps_b[0].tenant_id == tenant_b.id


@pytest.mark.django_db
def test_cross_department_filtra_corretamente():
    """A consulta por departamento deve ser restrita ao tenant dono."""
    tenant = Tenant.objects.create(name="Empresa A")
    dep_fin = Department.objects.create(tenant=tenant, name="Financeiro")
    dep_ops = Department.objects.create(tenant=tenant, name="Operações")

    financeiros = list(Department.objects.tenant(tenant.id).filter(pk=dep_fin.id))
    operacoes = list(Department.objects.tenant(tenant.id).filter(pk=dep_ops.id))

    assert [d.name for d in financeiros] == ["Financeiro"]
    assert [d.name for d in operacoes] == ["Operações"]


@pytest.mark.django_db
def test_tenant_suspenso_nao_inicia_sessao():
    """Tenant com status diferente de ACTIVE não pode operar agentes."""
    tenant = Tenant.objects.create(name="Empresa Inadimplente", active_plan_status="PAST_DUE")

    assert tenant.is_active() is False
    assert tenant.active_plan_status == "PAST_DUE"