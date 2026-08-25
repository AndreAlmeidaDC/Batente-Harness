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
        assert McpPreset.objects.count() >= 34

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


class TestPresetsVerticaisBrasil:
    """Presets das verticais brasileiras (DeHor Labs): fiscal, agro e juridico."""

    @pytest.fixture(autouse=True)
    def seed(self, db):
        from django.core.management import call_command

        call_command("seed_mcp_presets", verbosity=0)

    def test_tres_presets_criados(self):
        nomes = set(
            McpPreset.objects.filter(
                categoria__in=["fiscal", "agro", "juridico"]
            ).values_list("nome", flat=True)
        )
        assert nomes == {"Fiscal Brasil", "Agro Brasil", "Juridico Brasil"}

    def test_fiscal_zero_cadastro(self):
        """Fiscal Brasil instala em 1 clique, sem API key."""
        p = McpPreset.objects.get(nome="Fiscal Brasil")
        assert p.categoria == "fiscal"
        assert p.requires_api_key is False
        assert p.config_fields == []
        assert p.transport_type == "STDIO"
        assert p.command == "uvx"
        assert "mcp-fiscal-brasil" in " ".join(p.args)

    def test_agro_zero_cadastro(self):
        """Agro Brasil instala em 1 clique, sem API key."""
        p = McpPreset.objects.get(nome="Agro Brasil")
        assert p.categoria == "agro"
        assert p.requires_api_key is False
        assert "mcp-agro-brasil" in " ".join(p.args)

    def test_juridico_requer_chave_datajud_com_campo_guiado(self):
        """Juridico Brasil pede DATAJUD_API_KEY com link de obtencao."""
        p = McpPreset.objects.get(nome="Juridico Brasil")
        assert p.categoria == "juridico"
        assert p.requires_api_key is True
        assert p.api_key_env_var == "DATAJUD_API_KEY"
        campo = p.config_fields[0]
        assert campo["name"] == "api_key"
        assert campo["required"] is True
        assert "cnj.jus.br" in campo["obtention_url"]

    def test_instalar_fiscal_cria_conector(self, supervisor_client, department):
        """Instalacao do preset Fiscal cria McpServerConnector ativo."""
        preset = McpPreset.objects.get(nome="Fiscal Brasil")
        response = supervisor_client.post(
            reverse("mcp_hub:mcp_instalar_preset", args=[preset.id])
        )
        assert response.status_code == 302
        assert McpServerConnector.objects.filter(
            department=department, name="Fiscal Brasil"
        ).exists()


class TestGoogleWorkspacePresets:
    """Presets oficiais do Google Workspace (Streamable HTTP + OAuth 2.0)."""

    EXPECTED = [
        ("Google Gmail (Oficial)", "email", "https://gmailmcp.googleapis.com/mcp/v1"),
        ("Google Drive (Oficial)", "docs", "https://drivemcp.googleapis.com/mcp/v1"),
        ("Google Docs (Oficial)", "docs", "https://docsmcp.googleapis.com/mcp/v1"),
        ("Google Sheets (Oficial)", "docs", "https://sheetsmcp.googleapis.com/mcp/v1"),
        ("Google Slides (Oficial)", "docs", "https://slidesmcp.googleapis.com/mcp/v1"),
        ("Google Calendar (Oficial)", "email", "https://calendarmcp.googleapis.com/mcp/v1"),
        ("Google Chat (Oficial)", "messaging", "https://chatmcp.googleapis.com/mcp/v1"),
        ("Google People (Oficial)", "crm", "https://people.googleapis.com/mcp/v1"),
    ]

    @pytest.fixture(autouse=True)
    def seed(self, db):
        from django.core.management import call_command
        call_command("seed_mcp_presets", verbosity=0)

    def test_8_google_presets_existem(self):
        nomes = set(
            McpPreset.objects.filter(
                nome__startswith="Google"
            ).values_list("nome", flat=True)
        )
        for nome, _, _ in self.EXPECTED:
            assert nome in nomes, f"Preset '{nome}' nao encontrado"

    def test_todos_streamable_http(self):
        for nome, _, _ in self.EXPECTED:
            p = McpPreset.objects.get(nome=nome)
            assert p.transport_type == "STREAMABLE_HTTP", f"{nome} nao e STREAMABLE_HTTP"

    def test_urls_corretas(self):
        for nome, _, url in self.EXPECTED:
            p = McpPreset.objects.get(nome=nome)
            assert p.endpoint_url == url, f"{nome} URL incorreta: {p.endpoint_url}"

    def test_oauth_config_fields(self):
        for nome, _, _ in self.EXPECTED:
            p = McpPreset.objects.get(nome=nome)
            assert len(p.config_fields) == 4, f"{nome} deve ter 4 config_fields OAuth"
            nomes_campos = {c["name"] for c in p.config_fields}
            assert nomes_campos == {"client_id", "client_secret", "access_token", "refresh_token"}

    def test_nao_requer_api_key(self):
        for nome, _, _ in self.EXPECTED:
            p = McpPreset.objects.get(nome=nome)
            assert p.requires_api_key is False, f"{nome} nao deve requerer API key"

    def test_categorias_corretas(self):
        for nome, cat, _ in self.EXPECTED:
            p = McpPreset.objects.get(nome=nome)
            assert p.categoria == cat, f"{nome} categoria incorreta: {p.categoria}"

    def test_instalar_sheets_cria_conector(self, supervisor_client, department):
        """Instalacao do Google Sheets (Oficial) redireciona para ativacao OAuth."""
        preset = McpPreset.objects.get(nome="Google Sheets (Oficial)")
        response = supervisor_client.post(
            reverse("mcp_hub:mcp_instalar_preset", args=[preset.id])
        )
        # Preset tem config_fields OAuth, entao redireciona para mcp_ativar_preset
        assert response.status_code == 302
        assert "/ativar/" in response.url

    def test_old_google_presets_desativados(self):
        """Presets Google community antigos devem estar desativados."""
        old_names = ["Gmail", "Google Sheets", "Google Docs"]
        for nome in old_names:
            exists = McpPreset.objects.filter(nome=nome, is_active=True).exists()
            assert not exists, f"Preset antigo '{nome}' ainda esta ativo"


class TestMicrosoftPresets:
    """Presets oficiais da Microsoft (M365 remotos + Azure locais)."""

    M365_REMOTE = [
        ("Microsoft 365 Mail (Oficial)", "email", "mcp_MailTools"),
        ("Microsoft 365 Calendar (Oficial)", "email", "mcp_CalendarTools"),
        ("Microsoft 365 User (Oficial)", "crm", "mcp_MeServer"),
        ("Microsoft 365 Copilot Chat (Oficial)", "messaging", "mcp_M365Copilot"),
        ("Microsoft Admin Center (Oficial)", "infra", "mcp_AdminTools"),
    ]

    AZURE_LOCAL = [
        ("Azure MCP (Oficial)", "infra", "STDIO"),
        ("Azure DevOps (Oficial)", "code", "STDIO"),
        ("Markitdown (Microsoft)", "docs", "STDIO"),
        ("Microsoft Dev Box (Oficial)", "infra", "STDIO"),
        ("Microsoft Clarity (Oficial)", "monitor", "STDIO"),
    ]

    @pytest.fixture(autouse=True)
    def seed(self, db):
        from django.core.management import call_command
        call_command("seed_mcp_presets", verbosity=0)

    def test_5_m365_remotos_existem(self):
        nomes = {n for n, _, _ in self.M365_REMOTE}
        todos = set(McpPreset.objects.values_list("nome", flat=True))
        for nome in nomes:
            assert nome in todos, f"Preset M365 '{nome}' nao encontrado"

    def test_m365_todos_streamable_http(self):
        for nome, _, _ in self.M365_REMOTE:
            p = McpPreset.objects.get(nome=nome)
            assert p.transport_type == "STREAMABLE_HTTP"

    def test_m365_url_template(self):
        for nome, _, server in self.M365_REMOTE:
            p = McpPreset.objects.get(nome=nome)
            assert "{tenant_id}" in p.endpoint_url
            assert server in p.endpoint_url

    def test_m365_oauth_config_fields(self):
        for nome, _, _ in self.M365_REMOTE:
            p = McpPreset.objects.get(nome=nome)
            nomes_campos = {c["name"] for c in p.config_fields}
            assert "tenant_id" in nomes_campos, f"{nome} precisa de tenant_id"
            assert "client_id" in nomes_campos, f"{nome} precisa de client_id"
            assert "client_secret" in nomes_campos, f"{nome} precisa de client_secret"
            assert "access_token" in nomes_campos, f"{nome} precisa de access_token"

    def test_5_azure_locais_existem(self):
        for nome, _, _ in self.AZURE_LOCAL:
            assert McpPreset.objects.filter(nome=nome).exists()

    def test_azure_devops_requer_pat(self):
        p = McpPreset.objects.get(nome="Azure DevOps (Oficial)")
        assert p.requires_api_key is True
        assert p.api_key_env_var == "AZURE_DEVOPS_PAT"

    def test_markitdown_zero_cadastro(self):
        p = McpPreset.objects.get(nome="Markitdown (Microsoft)")
        assert p.requires_api_key is False
        assert p.command == "uvx"

    def test_total_presets_ativos(self):
        """Total de presets ativos deve ser >= 56 (8 Google + 10 Microsoft + 38+ others)."""
        count = McpPreset.objects.filter(is_active=True).count()
        assert count >= 56
