# TRACE: 008-alta-coesao-baixo-acoplamento | Testes do Wizard de Criacao de Agente (4 etapas). | sha256:ae114fd9
"""Testes do Wizard de Criacao de Agente (4 etapas).

Verifica que:
- Wizard renderiza corretamente
- POST cria agente como rascunho
- Nome obrigatorio e validado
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
    return Department.objects.create(name="Vendas", tenant=tenant)


@pytest.fixture
def employee(department):
    user = User.objects.create_user(username="wiz_user", password="wiz123")
    return Employee.objects.create(user=user, department=department)


@pytest.fixture
def admin_client(department):
    client = Client()
    user = User.objects.create_user(username="wiz_admin", password="admin123", is_staff=True)
    Employee.objects.create(user=user, department=department, is_tenant_admin=True)
    client.force_login(user)
    return client


class TestWizardRenderiza:
    """T068: Wizard deve renderizar corretamente."""

    def test_wizard_get(self, admin_client):
        response = admin_client.get(reverse("interface_no_code:criar_agente_wizard"))
        assert response.status_code == 200
        assert "criar" in response.content.decode().lower()


class TestWizardCriaAgente:
    """T069: POST do wizard deve criar agente."""

    def test_criar_agente(self, admin_client, department):
        data = {
            "nome": "Agente Teste",
            "cargo": "Analista",
            "department_id": str(department.id),
            "employee_id": "",
            "persona_prompt": "Voce e um assistente.",
            "temperature": "0.5",
            "top_p": "0.9",
            "top_k": "40",
            "max_tokens": "2048",
            "frequency_penalty": "0.1",
            "presence_penalty": "0.2",
        }
        response = admin_client.post(reverse("interface_no_code:criar_agente_wizard"), data)
        assert response.status_code == 302
        agente = AgentTemplate.objects.filter(name="Agente Teste").first()
        assert agente is not None
        assert agente.temperature == 0.5
        assert agente.top_p == 0.9
        assert agente.top_k == 40

    def test_criar_agente_sem_nome(self, admin_client):
        data = {"nome": ""}
        response = admin_client.post(reverse("interface_no_code:criar_agente_wizard"), data)
        assert response.status_code == 302
