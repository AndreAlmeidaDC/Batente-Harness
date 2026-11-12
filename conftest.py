# TRACE: 008-alta-coesao-baixo-acoplamento | Configuração pytest do projeto. | sha256:3cf751a0
"""Configuração pytest do projeto."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import pytest
from django.test import override_settings

if TYPE_CHECKING:
    from django.contrib.auth.models import User
    from django.test import Client

    from multi_tenant.models import Department, Tenant


@dataclass(frozen=True)
class EmpresaIsolamento:
    """Empresa espelhada para testes de isolamento (item 31)."""

    tenant: Tenant
    departamento: Department
    usuario: User
    cliente: Client


@dataclass(frozen=True)
class DuasEmpresas:
    """Par de empresas A e B — acesso de A a objeto de B deve ser negado."""

    a: EmpresaIsolamento
    b: EmpresaIsolamento


@pytest.fixture
def duas_empresas(db) -> DuasEmpresas:
    """Duas empresas espelhadas com supervisores logados (item 31).

    Toda rota com ``<id>`` deve negar o acesso da empresa A ao objeto da
    empresa B com 404 (objeto fora do escopo) ou 403 (negado antes).

    Returns:
        DuasEmpresas com clientes já autenticados como supervisor.
    """
    from django.contrib.auth.models import User
    from django.test import Client

    from billing_byok.models import BillingPlan, TenantByokConfig
    from multi_tenant.models import Department, Employee, Tenant

    plano = BillingPlan.objects.create(
        name="Plano Isolamento",
        price_monthly=0,
        max_departments=10,
        max_agents_per_dept=10,
    )

    def _empresa(nome: str, usuario: str) -> EmpresaIsolamento:
        tenant = Tenant.objects.create(name=nome, active_plan_status="ACTIVE")
        TenantByokConfig.objects.create(tenant=tenant, plan=plano)
        raiz = Department.objects.create(
            tenant=tenant,
            name="Matriz",
            kind=Department.KIND_MATRIZ,
        )
        user = User.objects.create_user(username=usuario, password="senha-forte-123")
        Employee.objects.create(
            user=user,
            department=raiz,
            is_department_admin=True,
        )
        cliente = Client()
        assert cliente.login(username=usuario, password="senha-forte-123")
        return EmpresaIsolamento(
            tenant=tenant,
            departamento=raiz,
            usuario=user,
            cliente=cliente,
        )

    return DuasEmpresas(
        a=_empresa("Empresa A", "isolamento_a"),
        b=_empresa("Empresa B", "isolamento_b"),
    )


@pytest.fixture(autouse=True)
def checkpointer_temporario(tmp_path):
    """Isola o checkpointer do LangGraph em um arquivo SQLite por teste."""
    from agente_runtime.grafo import checkpointer

    checkpointer._CACHE.pop("checkpointer", None)
    with override_settings(LANGGRAPH_CHECKPOINTER_SQLITE=str(tmp_path / "langgraph.sqlite3")):
        yield
    checkpointer._CACHE.pop("checkpointer", None)
