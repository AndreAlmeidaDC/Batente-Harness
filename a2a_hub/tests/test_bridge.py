"""Testes do bridge A2A."""

import pytest
from unittest.mock import MagicMock, patch

from a2a_hub.models import A2aAgentCard
from a2a_hub.services.bridge import delegar_tarefa


@pytest.fixture
def tenant(db):
    from multi_tenant.models import Tenant

    return Tenant.objects.create(nome="Tenant Teste", slug="tenant-teste")


@pytest.fixture
def department(db, tenant):
    from multi_tenant.models import Department

    return Department.objects.create(tenant=tenant, nome="Depto Teste")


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
class TestDelegarTarefa:
    @patch("a2a_hub.services.bridge.httpx.Client")
    def test_sucesso(self, MockClient, agent_card):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "jsonrpc": "2.0",
            "id": "1",
            "result": {
                "task": {
                    "id": "task-123",
                    "status": {"state": "TASK_STATE_COMPLETED"},
                }
            },
        }
        MockClient.return_value.__enter__ = MagicMock(return_value=MockClient)
        MockClient.return_value.__exit__ = MagicMock(return_value=False)
        MockClient.post.return_value = mock_resp

        result = delegar_tarefa(agent_card, "Ola, agente!")

        assert "resultado" in result
        assert result["resultado"]["task_id"] == "task-123"
        assert result["resultado"]["status"] == "TASK_STATE_COMPLETED"
        assert result["duracao_ms"] >= 0

    @patch("a2a_hub.services.bridge.httpx.Client")
    def test_erro_http(self, MockClient, agent_card):
        mock_resp = MagicMock()
        mock_resp.status_code = 500
        mock_resp.text = "Internal Server Error"
        MockClient.return_value.__enter__ = MagicMock(return_value=MockClient)
        MockClient.return_value.__exit__ = MagicMock(return_value=False)
        MockClient.post.return_value = mock_resp

        result = delegar_tarefa(agent_card, "Ola!")

        assert "erro" in result
        assert "500" in result["erro"]

    @patch("a2a_hub.services.bridge.httpx.Client")
    def test_timeout(self, MockClient, agent_card):
        MockClient.return_value.__enter__ = MagicMock(return_value=MockClient)
        MockClient.return_value.__exit__ = MagicMock(return_value=False)
        MockClient.post.side_effect = Exception("Connection timeout")

        result = delegar_tarefa(agent_card, "Ola!")

        assert "erro" in result
        assert "timeout" in result["erro"].lower() or "Connection" in result["erro"]
