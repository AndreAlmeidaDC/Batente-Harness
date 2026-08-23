"""Testes das views do A2A Hub."""

import pytest
from django.test import Client
from django.urls import reverse

from a2a_hub.models import A2aAgentCard


@pytest.fixture
def tenant(db):
    from multi_tenant.models import Tenant

    return Tenant.objects.create(nome="Tenant Teste", slug="tenant-teste")


@pytest.fixture
def department(db, tenant):
    from multi_tenant.models import Department

    return Department.objects.create(tenant=tenant, nome="Depto Teste")


@pytest.fixture
def employee(db, department):
    from multi_tenant.models import Employee
    from django.contrib.auth.models import User

    user = User.objects.create_user(username="supervisor", password="test123")
    return Employee.objects.create(
        user=user,
        department=department,
        tenant=department.tenant,
        cargo="Supervisor",
        is_department_admin=True,
    )


@pytest.fixture
def auth_client(db, employee):
    client = Client()
    client.force_login(employee.user)
    return client


@pytest.fixture
def agent_card(db, tenant, department):
    return A2aAgentCard.objects.create(
        tenant=tenant,
        department=department,
        nome="Agente Teste",
        card_type="local",
        endpoint_url="http://localhost:9999/a2a",
    )


@pytest.mark.django_db
class TestA2aLista:
    def test_status_code(self, auth_client):
        resp = auth_client.get(reverse("a2a_hub:a2a_lista"))
        assert resp.status_code == 200

    def test_template(self, auth_client):
        resp = auth_client.get(reverse("a2a_hub:a2a_lista"))
        assert "a2a_lista.html" in [t.name for t in resp.templates]

    def test_busca(self, auth_client, agent_card):
        resp = auth_client.get(reverse("a2a_hub:a2a_lista") + "?q=Agente")
        assert resp.status_code == 200
        assert "Agente Teste" in resp.content.decode()


@pytest.mark.django_db
class TestA2aForm:
    def test_novo(self, auth_client):
        resp = auth_client.get(reverse("a2a_hub:a2a_novo"))
        assert resp.status_code == 200

    def test_criar(self, auth_client, department):
        resp = auth_client.post(
            reverse("a2a_hub:a2a_novo"),
            {
                "nome": "Novo Agente",
                "descricao": "Desc",
                "card_type": "local",
                "endpoint_url": "http://localhost:8888/a2a",
                "auth_type": "none",
                "version": "1.0",
            },
        )
        assert resp.status_code == 302
        assert A2aAgentCard.objects.filter(nome="Novo Agente").exists()

    def test_editar(self, auth_client, agent_card):
        resp = auth_client.get(
            reverse("a2a_hub:a2a_editar", args=[agent_card.id])
        )
        assert resp.status_code == 200


@pytest.mark.django_db
class TestA2aDetalhe:
    def test_detalhe(self, auth_client, agent_card):
        resp = auth_client.get(
            reverse("a2a_hub:a2a_detalhe", args=[agent_card.id])
        )
        assert resp.status_code == 200
        assert "Agente Teste" in resp.content.decode()


@pytest.mark.django_db
class TestA2aToggle:
    def test_toggle(self, auth_client, agent_card):
        assert agent_card.is_active is True
        resp = auth_client.post(
            reverse("a2a_hub:a2a_toggle", args=[agent_card.id])
        )
        assert resp.status_code == 302
        agent_card.refresh_from_db()
        assert agent_card.is_active is False


@pytest.mark.django_db
class TestA2aImportar:
    def test_importar_get(self, auth_client):
        resp = auth_client.get(reverse("a2a_hub:a2a_importar"))
        assert resp.status_code == 200
