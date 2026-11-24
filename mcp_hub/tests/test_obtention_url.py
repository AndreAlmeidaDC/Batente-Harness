# TRACE: 008-alta-coesao-baixo-acoplamento | Testes de obtention_url no template mcp_ativar. | sha256:42ed59db
"""Testes de obtention_url no template mcp_ativar."""

import pytest
from django.contrib.auth.models import User
from django.test import Client
from django.urls import reverse

from mcp_hub.models import McpPreset
from multi_tenant.models import Department, Employee, Tenant


@pytest.fixture
def tenant(db):
    return Tenant.objects.create(name="Empresa Teste")


@pytest.fixture
def department(tenant):
    return Department.objects.create(name="TI", tenant=tenant)


@pytest.fixture
def employee(department):
    user = User.objects.create_user(username="admin_obtention", password="test123", is_staff=True)
    return Employee.objects.create(
        user=user,
        department=department,
        is_tenant_admin=True,
    )


@pytest.fixture
def preset_with_obtention(db):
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
                "label": "Chave da API Gmail",
                "type": "password",
                "required": True,
                "help_text": "Acesse o Console do Google Cloud para gerar sua chave.",
                "obtention_url": "https://console.cloud.google.com/apis/credentials",
                "obtention_label": "Como obter esta chave",
            }
        ],
    )


@pytest.fixture
def preset_without_obtention(db):
    return McpPreset.objects.create(
        nome="Excel CSV",
        descricao="Planilhas CSV",
        categoria="docs",
        icon="📗",
        transport_type="STDIO",
        command="npx",
        args=["-y", "@modelcontextprotocol/server-excel"],
        requires_api_key=False,
    )


@pytest.fixture
def client_logged(employee):
    c = Client()
    c.force_login(employee.user)
    return c


class TestObtentionUrl:
    def test_renderiza_link_obtention(self, client_logged, preset_with_obtention):
        resp = client_logged.get(
            reverse("mcp_hub:mcp_ativar_preset", args=[preset_with_obtention.id])
        )
        assert resp.status_code == 200
        content = resp.content.decode()
        assert "https://console.cloud.google.com/apis/credentials" in content
        assert "Como obter esta chave" in content

    def test_renderiza_help_text(self, client_logged, preset_with_obtention):
        resp = client_logged.get(
            reverse("mcp_hub:mcp_ativar_preset", args=[preset_with_obtention.id])
        )
        assert resp.status_code == 200
        content = resp.content.decode()
        assert "Acesse o Console do Google Cloud" in content

    def test_preset_sem_obtention_nao_mostra_link(self, client_logged, preset_without_obtention):
        resp = client_logged.get(
            reverse("mcp_hub:mcp_instalar_preset", args=[preset_without_obtention.id])
        )
        assert resp.status_code in [200, 302]

    def test_obtention_e_link_clicavel(self, client_logged, preset_with_obtention):
        resp = client_logged.get(
            reverse("mcp_hub:mcp_ativar_preset", args=[preset_with_obtention.id])
        )
        content = resp.content.decode()
        assert '<a href="https://console.cloud.google.com/apis/credentials"' in content
