"""Testes dos modelos MCP Hub (McpPreset, McpServerConnector)."""

import pytest
from mcp_hub.models import McpPreset, McpServerConnector
from multi_tenant.models import Department, Tenant


@pytest.fixture
def tenant(db):
    return Tenant.objects.create(name="Empresa Teste")


@pytest.fixture
def department(tenant):
    return Department.objects.create(name="TI", tenant=tenant)


@pytest.fixture
def preset(db):
    return McpPreset.objects.create(
        nome="GitHub",
        descricao="Repositorios e issues GitHub",
        categoria="code",
        icon="\U0001f419",
        transport_type="STDIO",
        command="npx",
        args=["-y", "@modelcontextprotocol/server-github"],
        requires_api_key=True,
        api_key_env_var="GITHUB_TOKEN",
    )


@pytest.fixture
def connector(tenant, department):
    return McpServerConnector.objects.create(
        tenant=tenant,
        department=department,
        name="GitHub Corp",
        transport_type="STDIO",
        command="npx",
        args=["-y", "@modelcontextprotocol/server-github"],
        is_active=True,
    )


class TestMcpPresetModel:

    def test_creation(self, preset):
        assert preset.nome == "GitHub"
        assert preset.categoria == "code"
        assert preset.requires_api_key is True
        assert preset.transport_type == "STDIO"

    def test_str(self, preset):
        assert str(preset) == "GitHub"

    def test_defaults(self, db):
        p = McpPreset.objects.create(nome="Test", descricao="d", categoria="outros", transport_type="STDIO")
        assert p.requires_api_key is False
        assert p.is_active is True


class TestMcpServerConnectorModel:

    def test_creation(self, connector):
        assert connector.name == "GitHub Corp"
        assert connector.is_active is True
        assert connector.health_status == "unknown"

    def test_str(self, connector):
        assert "GitHub Corp" in str(connector)

    def test_tenant_relation(self, connector, tenant):
        assert connector.tenant == tenant

    def test_department_relation(self, connector, department):
        assert connector.department == department

    def test_user_config_default(self, connector):
        assert connector.user_config == {}

    def test_health_status_default(self, connector):
        assert connector.health_status == "unknown"
