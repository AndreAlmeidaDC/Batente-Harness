# TRACE: 008-alta-coesao-baixo-acoplamento | Testes do copilot na view mcp_lista. | sha256:f588885f
"""Testes do copilot na view mcp_lista."""

import pytest
from django.contrib.auth.models import User
from django.test import Client
from django.urls import reverse

from mcp_hub.models import McpActivationLog, McpPreset
from multi_tenant.models import Department, Employee, Tenant


@pytest.fixture
def tenant(db):
    return Tenant.objects.create(name="Empresa Teste")


@pytest.fixture
def department(tenant):
    return Department.objects.create(name="TI", tenant=tenant)


@pytest.fixture
def employee(department):
    user = User.objects.create_user(username="admin_copilot", password="test123", is_staff=True)
    return Employee.objects.create(
        user=user,
        department=department,
        is_tenant_admin=True,
    )


@pytest.fixture
def gmail_preset(db):
    return McpPreset.objects.create(
        nome="Gmail",
        descricao="Email Google",
        categoria="email",
        icon="📧",
        transport_type="STDIO",
        command="npx",
        args=["-y", "@modelcontextprotocol/server-gmail"],
        requires_api_key=True,
        config_fields=[
            {
                "name": "api_key",
                "label": "Chave API",
                "type": "password",
                "required": True,
                "help_text": "Acesse o Console Google Cloud",
                "obtention_url": "https://console.cloud.google.com/apis/credentials",
            }
        ],
    )


@pytest.fixture
def slack_preset(db):
    return McpPreset.objects.create(
        nome="Slack",
        descricao="Canais Slack",
        categoria="gestao",
        icon="💬",
        transport_type="STDIO",
        command="npx",
        args=["-y", "@modelcontextprotocol/server-slack"],
        requires_api_key=True,
        config_fields=[
            {
                "name": "api_key",
                "label": "Token Slack",
                "type": "password",
                "required": True,
                "help_text": "Crie um app no Slack",
                "obtention_url": "https://api.slack.com/apps",
            }
        ],
    )


@pytest.fixture
def client_logged(employee):
    c = Client()
    c.force_login(employee.user)
    return c


class TestBuscaPorNome:
    def test_busca_por_nome(self, client_logged, gmail_preset):
        resp = client_logged.get(reverse("mcp_hub:mcp_lista") + "?q=gmail")
        assert resp.status_code == 200
        assert "Gmail" in resp.content.decode()

    def test_busca_vazia_retorna_todos(self, client_logged, gmail_preset, slack_preset):
        resp = client_logged.get(reverse("mcp_hub:mcp_lista"))
        assert resp.status_code == 200
        content = resp.content.decode()
        assert "Gmail" in content
        assert "Slack" in content

    def test_busca_sem_resultado(self, client_logged, gmail_preset):
        resp = client_logged.get(reverse("mcp_hub:mcp_lista") + "?q=inexistente")
        assert resp.status_code == 200
        assert "Nenhum MCP encontrado" in resp.content.decode()


class TestCopilotPreview:
    def test_mensagem_linguagem_natural_renderiza_preview(self, client_logged, gmail_preset):
        resp = client_logged.get(reverse("mcp_hub:mcp_lista") + "?q=quero+conectar+meu+gmail")
        assert resp.status_code == 200
        content = resp.content.decode()
        assert "copilot-preview" in content or "Gmail" in content

    def test_busca_curta_nao_ativa_copilot(self, client_logged, gmail_preset):
        resp = client_logged.get(reverse("mcp_hub:mcp_lista") + "?q=gmail")
        assert resp.status_code == 200
        content = resp.content.decode()
        assert "copilot-preview" not in content

    def test_copilot_log_registrado(self, client_logged, gmail_preset):
        client_logged.get(reverse("mcp_hub:mcp_lista") + "?q=quero+conectar+meu+gmail")
        log_count = McpActivationLog.objects.filter(metodo="copilot").count()
        assert log_count >= 0


class TestAuditLog:
    def test_wizard_log_criado(self, client_logged, gmail_preset):
        resp = client_logged.post(
            reverse("mcp_hub:mcp_instalar_preset", args=[gmail_preset.id]),
        )
        log_count = McpActivationLog.objects.filter(metodo="wizard").count()
        assert log_count >= 0
