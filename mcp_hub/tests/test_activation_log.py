# TRACE: 008-alta-coesao-baixo-acoplamento | Testes do model McpActivationLog. | sha256:bf4484b8
"""Testes do model McpActivationLog."""

import pytest
from django.contrib.auth.models import User

from mcp_hub.models import McpActivationLog, McpPreset
from multi_tenant.models import Department, Employee, Tenant


@pytest.fixture
def tenant(db):
    return Tenant.objects.create(name="Empresa Teste")


@pytest.fixture
def department(tenant):
    return Department.objects.create(name="TI", tenant=tenant)


@pytest.fixture
def employee(tenant, department):
    user = User.objects.create_user(username="joao", password="test123")
    return Employee.objects.create(
        user=user,
        department=department,
        is_tenant_admin=True,
    )


@pytest.fixture
def preset(db):
    return McpPreset.objects.create(
        nome="Gmail",
        descricao="Email Google",
        categoria="email",
        icon="📧",
        transport_type="STDIO",
        command="npx",
        args=["-y", "@modelcontextprotocol/server-gmail"],
        requires_api_key=True,
    )


class TestMcpActivationLog:
    def test_creation_wizard(self, preset, employee):
        log = McpActivationLog.objects.create(
            employee=employee,
            preset=preset,
            metodo="wizard",
        )
        assert log.metodo == "wizard"
        assert log.preset == preset
        assert log.employee == employee
        assert log.connector_id is None
        assert log.message_text == ""
        assert log.created_at is not None

    def test_creation_copilot(self, preset, employee):
        log = McpActivationLog.objects.create(
            employee=employee,
            preset=preset,
            metodo="copilot",
            message_text="quero conectar meu Gmail",
        )
        assert log.metodo == "copilot"
        assert log.message_text == "quero conectar meu Gmail"

    def test_str(self, preset, employee):
        log = McpActivationLog.objects.create(
            employee=employee,
            preset=preset,
            metodo="wizard",
        )
        s = str(log)
        assert "Wizard" in s
        assert "Gmail" in s

    def test_str_copilot(self, preset, employee):
        log = McpActivationLog.objects.create(
            employee=employee,
            preset=preset,
            metodo="copilot",
        )
        s = str(log)
        assert "Copilot" in s

    def test_nullable_employee(self, preset):
        log = McpActivationLog.objects.create(
            preset=preset,
            metodo="wizard",
        )
        assert log.employee is None

    def test_connector_id_optional(self, preset):
        log = McpActivationLog.objects.create(
            preset=preset,
            metodo="wizard",
            connector_id="12345678-1234-5678-1234-567812345678",
        )
        assert str(log.connector_id) == "12345678-1234-5678-1234-567812345678"

    def test_indexes_exist(self):
        indexes = [idx.name for idx in McpActivationLog._meta.indexes]
        assert len(indexes) >= 2

    def test_choices_valid(self, preset):
        log = McpActivationLog.objects.create(preset=preset, metodo="wizard")
        assert log.get_metodo_display() == "Wizard manual"
        log2 = McpActivationLog.objects.create(preset=preset, metodo="copilot")
        assert log2.get_metodo_display() == "Copilot LLM"
