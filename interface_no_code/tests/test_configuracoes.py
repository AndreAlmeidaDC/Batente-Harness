"""Testes da pagina de configuracoes consolidada.

Verifica que:
- Configuracoes renderiza
- BYOK config funciona
- Departamento CRUD funciona
"""

import pytest
from django.test import Client
from django.contrib.auth.models import User
from django.urls import reverse

from billing_byok.models import TenantByokConfig
from multi_tenant.models import Department, Employee, Tenant


@pytest.fixture
def tenant(db):
    return Tenant.objects.create(name="Empresa Teste")


@pytest.fixture
def department(tenant):
    return Department.objects.create(name="TI", tenant=tenant)


@pytest.fixture
def admin_client(department):
    client = Client()
    user = User.objects.create_user(username="config_admin", password="admin123", is_staff=True)
    Employee.objects.create(user=user, department=department, is_tenant_admin=True)
    client.force_login(user)
    return client


class TestConfiguracoes:
    """T080: Pagina de configuracoes deve renderizar."""

    def test_renderiza(self, admin_client):
        response = admin_client.get(reverse("interface_no_code:configuracoes"))
        assert response.status_code == 200
        html = response.content.decode()
        assert "Configuracoes" in html
        assert "Modelos LLM" in html
        assert "Financeiro" not in html


class TestConfigByok:
    """T081: Config BYOK deve funcionar."""

    def test_renderiza(self, admin_client, tenant):
        from billing_byok.models import BillingPlan
        plan = BillingPlan.objects.create(name="Basico", price_monthly=0)
        TenantByokConfig.objects.create(tenant=tenant, plan=plan)
        response = admin_client.get(reverse("interface_no_code:configuracoes_byok"))
        assert response.status_code == 200

    def test_post(self, admin_client, tenant):
        from billing_byok.models import BillingPlan
        plan = BillingPlan.objects.create(name="Basico", price_monthly=0)
        TenantByokConfig.objects.create(tenant=tenant, plan=plan)
        data = {"byok_api_key": "sk-test", "platform_api_key": "", "byok_model_name": "gpt-4o"}
        response = admin_client.post(reverse("interface_no_code:configuracoes_byok"), data)
        assert response.status_code == 302
        config = TenantByokConfig.objects.get(tenant=tenant)
        assert config.byok_model_name == "gpt-4o"


class TestConfigDepartamento:
    """T082: Departamento CRUD deve funcionar."""

    def test_novo_renderiza(self, admin_client):
        response = admin_client.get(reverse("interface_no_code:configuracoes_departamento_novo"))
        assert response.status_code == 200

    def test_novo_post(self, admin_client, tenant):
        data = {"nome": "Novo Depto"}
        response = admin_client.post(reverse("interface_no_code:configuracoes_departamento_novo"), data)
        assert response.status_code == 302
        assert Department.objects.filter(tenant=tenant, name="Novo Depto").exists()
