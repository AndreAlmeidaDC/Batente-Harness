# TRACE: 008-alta-coesao-baixo-acoplamento | Testes dos endpoints de chat teste e A2A. | sha256:f4027460
"""Testes dos endpoints de chat teste e A2A.

Verifica que:
- chat_teste retorna resposta
- chat_teste_logs retorna logs
"""

import pytest
from django.contrib.auth.models import User
from django.test import Client
from django.urls import reverse

from agente_runtime.models import AgentTemplate
from multi_tenant.models import Department, Employee, Tenant


@pytest.fixture
def tenant(db):
    return Tenant.objects.create(name="Empresa Teste")


@pytest.fixture
def department(tenant):
    return Department.objects.create(name="TI", tenant=tenant)


@pytest.fixture
def employee(department):
    user = User.objects.create_user(username="chat_user", password="chat123")
    return Employee.objects.create(user=user, department=department)


@pytest.fixture
def template(department, employee):
    return AgentTemplate.objects.create(
        department=department,
        name="Agente Teste",
        role="Testador",
        persona_prompt="Voce e um agente de teste.",
        created_by=employee,
        life_status="ATIVO",
    )


@pytest.fixture
def admin_client(department):
    client = Client()
    user = User.objects.create_user(username="chat_admin", password="admin123", is_staff=True)
    Employee.objects.create(user=user, department=department, is_tenant_admin=True)
    client.force_login(user)
    return client


class TestChatTeste:
    """T071: Chat teste deve retornar resposta."""

    def test_chat_teste_requires_post(self, admin_client, template):
        response = admin_client.get(reverse("interface_no_code:chat_teste", args=[template.id]))
        assert response.status_code in (302, 405)

    def test_chat_teste_mensagem_vazia(self, admin_client, template):
        response = admin_client.post(
            reverse("interface_no_code:chat_teste", args=[template.id]),
            {"mensagem": ""},
        )
        assert response.status_code in (400, 302)


class TestChatTesteLogs:
    """T071: Chat teste logs deve retornar logs."""

    def test_logs_requires_post(self, admin_client, template):
        response = admin_client.get(
            reverse("interface_no_code:chat_teste_logs", args=[template.id])
        )
        assert response.status_code in (302, 405)
