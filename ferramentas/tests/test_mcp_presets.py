"""Testes dos presets MCP.

Verifica que:
- Presets são seedados corretamente
- Instalação cria McpServerConnector
- Duplicata é bloqueada
- View renderiza corretamente
"""

import pytest
from django.test import Client
from django.contrib.auth.models import User
from django.urls import reverse

from mcp_hub.models import McpPreset, McpServerConnector
from multi_tenant.models import Department, Tenant


@pytest.fixture
def tenant(db):
    return Tenant.objects.create(name="Empresa Teste")


@pytest.fixture
def department(tenant):
    return Department.objects.create(name="Vendas", tenant=tenant)


@pytest.fixture
def preset(db):
    return McpPreset.objects.create(
        nome="Test MCP",
        descricao="MCP de teste",
        categoria="outros",
        transport_type="STDIO",
        command="npx",
        args=["-y", "test-mcp"],
    )


@pytest.fixture
def supervisor_client(department):
    client = Client()
    user = User.objects.create_user(username="sup_test", password="sup123", is_staff=True)
    from multi_tenant.models import Employee
    Employee.objects.create(user=user, department=department, is_department_admin=True)
    client.force_login(user)
    return client


class TestMcpPresetModel:
    """T056: McpPreset deve ser criado corretamente."""

    def test_preset_creation(self, preset):
        assert preset.nome == "Test MCP"
        assert preset.categoria == "outros"
        assert preset.transport_type == "STDIO"
        assert preset.requires_api_key is False

    def test_preset_str(self, preset):
        assert str(preset) == "Test MCP"


class TestSeedMcpPresets:
    """T057: Seed command deve criar presets."""

    def test_seed_creates_presets(self, db):
        from django.core.management import call_command
        call_command("seed_mcp_presets", verbosity=0)
        assert McpPreset.objects.count() >= 26

    def test_seed_is_idempotent(self, db):
        from django.core.management import call_command
        call_command("seed_mcp_presets", verbosity=0)
        count1 = McpPreset.objects.count()
        call_command("seed_mcp_presets", verbosity=0)
        count2 = McpPreset.objects.count()
        assert count1 == count2


class TestMcpInstalarPreset:
    """T060: Instalação de preset deve criar McpServerConnector."""

    def test_instalar_preset(self, supervisor_client, department, preset):
        response = supervisor_client.post(
            reverse("mcp_hub:mcp_instalar_preset", args=[preset.id])
        )
        assert response.status_code == 302
        assert McpServerConnector.objects.filter(
            department=department, name="Test MCP"
        ).exists()

    def test_instalar_preset_duplicado(self, supervisor_client, department, preset):
        McpServerConnector.objects.create(
            tenant=department.tenant,
            department=department,
            name="Test MCP",
            transport_type="STDIO",
            command="npx",
        )
        response = supervisor_client.post(
            reverse("mcp_hub:mcp_instalar_preset", args=[preset.id])
        )
        assert response.status_code == 302
        assert McpServerConnector.objects.filter(department=department, name="Test MCP").count() == 1
