"""Testes dos servicos MCP Hub (credentials)."""

import pytest
from unittest.mock import patch, MagicMock
from mcp_hub.services.credentials import McpCredentialService


class TestMcpCredentialService:

    def test_is_not_singleton(self):
        s1 = McpCredentialService()
        s2 = McpCredentialService()
        assert isinstance(s1, McpCredentialService)
        assert isinstance(s2, McpCredentialService)

    @patch("mcp_hub.services.credentials.obter_adaptador_vault")
    def test_salvar_e_obter(self, mock_vault):
        mock_v = MagicMock()
        mock_vault.return_value = mock_v
        mock_v.set_secret.return_value = "vault:tenant_mcp_Brave_api_key"
        mock_v.get_secret.return_value = "brave_key_123"

        svc = McpCredentialService()
        ref = svc.salvar_credencial("t1", "Brave", "api_key", "brave_key_123")
        assert ref == "vault:tenant_mcp_Brave_api_key"
        valor = svc.obter_credencial(ref)
        assert valor == "brave_key_123"

    @patch("mcp_hub.services.credentials.obter_adaptador_vault")
    def test_rotacionar(self, mock_vault):
        mock_v = MagicMock()
        mock_vault.return_value = mock_v

        svc = McpCredentialService()
        svc.rotacionar_credencial("vault:old_ref", "new_key_456")
        mock_v.rotate_secret.assert_called_once_with("vault:old_ref", "new_key_456")

    @patch("mcp_hub.services.credentials.obter_adaptador_vault")
    def test_revogar(self, mock_vault):
        mock_v = MagicMock()
        mock_vault.return_value = mock_v

        svc = McpCredentialService()
        svc.revogar_credencial("vault:to_revoke")
        mock_v.revoke_secret.assert_called_once_with("vault:to_revoke")

    @patch("mcp_hub.services.credentials.obter_adaptador_vault")
    def test_mascarar(self, mock_vault):
        mock_v = MagicMock()
        mock_vault.return_value = mock_v
        mock_v.get_secret.return_value = "brave_key_1234567890"

        svc = McpCredentialService()
        mascarado = svc.mascarar_credencial("vault:ref")
        assert "brav" in mascarado
        assert "7890" in mascarado

    @patch("mcp_hub.services.credentials.obter_adaptador_vault")
    def test_mascarar_curta(self, mock_vault):
        mock_v = MagicMock()
        mock_vault.return_value = mock_v
        mock_v.get_secret.return_value = "abc"

        svc = McpCredentialService()
        mascarado = svc.mascarar_credencial("vault:ref")
        assert mascarado == "***"

    @patch("mcp_hub.services.credentials.obter_adaptador_vault")
    def test_mascarar_vazia(self, mock_vault):
        svc = McpCredentialService()
        assert svc.mascarar_credencial("") == ""
        assert svc.mascarar_credencial(None) == ""

    @patch("mcp_hub.services.credentials.obter_adaptador_vault")
    def test_injetar_env_vars(self, mock_vault, db):
        from mcp_hub.models import McpPreset, McpServerConnector
        from multi_tenant.models import Department, Tenant

        mock_v = MagicMock()
        mock_vault.return_value = mock_v
        mock_v.get_secret.return_value = "my_api_key"

        preset = McpPreset.objects.create(
            nome="Brave", descricao="d", categoria="busca",
            transport_type="SSE", requires_api_key=True, api_key_env_var="BRAVE_API_KEY",
        )
        tenant = Tenant.objects.create(name="T")
        dept = Department.objects.create(name="D", tenant=tenant)
        conn = McpServerConnector.objects.create(
            tenant=tenant, department=dept, name="Brave",
            transport_type="SSE", api_key_vault_ref="vault:brave_ref",
            preset_origin=preset,
        )

        svc = McpCredentialService()
        envs = svc.injetar_env_vars(conn)
        assert "BRAVE_API_KEY" in envs
        assert envs["BRAVE_API_KEY"] == "my_api_key"

    @patch("mcp_hub.services.credentials.obter_adaptador_vault")
    def test_injetar_sem_ref(self, mock_vault, db):
        from mcp_hub.models import McpServerConnector
        from multi_tenant.models import Department, Tenant

        tenant = Tenant.objects.create(name="T2")
        dept = Department.objects.create(name="D2", tenant=tenant)
        conn = McpServerConnector.objects.create(
            tenant=tenant, department=dept, name="NoKey",
            transport_type="STDIO",
        )

        svc = McpCredentialService()
        envs = svc.injetar_env_vars(conn)
        assert envs == {}
