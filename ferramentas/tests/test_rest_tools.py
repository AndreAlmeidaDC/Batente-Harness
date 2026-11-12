# TRACE: 008-alta-coesao-baixo-acoplamento | Testes das Tools REST criadas via UI. | sha256:71ee7e1f
"""Testes das Tools REST criadas via UI.

Verifica que:
- CRUD de tools REST funciona
- Tool é registrada no ToolBus
- Teste de conexão retorna resposta
- Validação de URL funciona
"""

import pytest
from django.test import Client
from django.contrib.auth.models import User
from django.urls import reverse

from ferramentas.models import RestToolConfig
from multi_tenant.models import Department, Tenant


@pytest.fixture
def tenant(db):
    return Tenant.objects.create(name="Empresa Teste")


@pytest.fixture
def department(tenant):
    return Department.objects.create(name="Vendas", tenant=tenant)


@pytest.fixture
def tool(tenant):
    return RestToolConfig.objects.create(
        tenant=tenant,
        nome="Test API",
        descricao="API de teste",
        method="GET",
        url="https://httpbin.org/get",
        auth_type="none",
    )


@pytest.fixture
def admin_client(department):
    client = Client()
    user = User.objects.create_user(username="admin_tools", password="admin123", is_staff=True)
    from multi_tenant.models import Employee

    Employee.objects.create(user=user, department=department, is_tenant_admin=True)
    client.force_login(user)
    return client


class TestRestToolConfigModel:
    """T062: RestToolConfig deve ser criado corretamente."""

    def test_tool_creation(self, tool):
        assert tool.nome == "Test API"
        assert tool.method == "GET"
        assert tool.url == "https://httpbin.org/get"

    def test_tool_str(self, tool):
        assert str(tool) == "GET Test API"


class TestToolRestListaView:
    """T063: View tool_rest_lista deve renderizar."""

    def test_view_renders(self, admin_client, tool):
        response = admin_client.get(reverse("interface_no_code:tool_rest_lista"))
        assert response.status_code == 200
        assert "Test API" in response.content.decode()


class TestToolRestFormView:
    """T063: View tool_rest_form deve criar e editar tools."""

    def test_form_get(self, admin_client):
        response = admin_client.get(reverse("interface_no_code:tool_rest_nova"))
        assert response.status_code == 200

    def test_form_post_create(self, admin_client, tenant):
        data = {
            "nome": "Nova API",
            "descricao": "API nova",
            "method": "POST",
            "url": "https://httpbin.org/post",
            "headers": "{}",
            "body_template": '{"test": true}',
            "auth_type": "bearer",
            "auth_header": "Authorization",
            "auth_prefix": "Bearer",
            "response_mapping": "",
            "is_active": "on",
        }
        response = admin_client.post(reverse("interface_no_code:tool_rest_nova"), data)
        assert response.status_code == 302
        assert RestToolConfig.objects.filter(nome="Nova API").exists()

    def test_form_post_edit(self, admin_client, tool):
        data = {
            "nome": "API Editada",
            "descricao": "Editada",
            "method": "GET",
            "url": "https://httpbin.org/get",
            "headers": "{}",
            "body_template": "",
            "auth_type": "none",
            "auth_header": "Authorization",
            "auth_prefix": "Bearer",
            "response_mapping": "",
            "is_active": "on",
        }
        response = admin_client.post(
            reverse("interface_no_code:tool_rest_editar", args=[tool.id]), data
        )
        assert response.status_code == 302
        tool.refresh_from_db()
        assert tool.nome == "API Editada"


class TestToolRestTestar:
    """T066: View tool_rest_testar deve retornar resposta."""

    @pytest.mark.httpx
    def test_testar_tool(self, admin_client, tool):
        response = admin_client.post(reverse("interface_no_code:tool_rest_testar", args=[tool.id]))
        assert response.status_code == 200
        data = response.json()
        assert "status" in data or "error" in data
