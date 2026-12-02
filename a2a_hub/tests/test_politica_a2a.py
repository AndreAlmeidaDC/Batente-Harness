# TRACE: 008-alta-coesao-baixo-acoplamento | Testes do enforcement da Política de IA em ''delegar_tarefa'' (A2A). | sha256:03b1f516
# TRACE: politica-ia | Testes do enforcement da Política de IA no bridge A2A | sha256:pendente
"""Testes do enforcement da Política de IA em ``delegar_tarefa`` (A2A).

O bridge é fail-closed: sem política ativa liberando A2A com domínios
explícitos, nenhuma delegação sai do tenant.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from a2a_hub.models import A2aAgentCard
from a2a_hub.services.bridge import delegar_tarefa
from interface_no_code.models import PoliticaIA
from multi_tenant.models import Department, Tenant


@pytest.fixture
def tenant(db):
    return Tenant.objects.create(name="Tenant Politica A2A")


@pytest.fixture
def department(db, tenant):
    return Department.objects.create(tenant=tenant, name="TI")


@pytest.fixture
def card(db, tenant, department):
    return A2aAgentCard.objects.create(
        tenant=tenant,
        department=department,
        nome="Agente Remoto",
        card_type="local",
        endpoint_url="http://localhost:9999/a2a",
    )


def _politica(tenant, **kwargs) -> PoliticaIA:
    dados = {
        "versao": 1,
        "ativo": True,
        "a2a_habilitado": True,
        "a2a_autenticacao_obrigatoria": False,
        "a2a_endpoints_permitidos": "localhost",
    }
    dados.update(kwargs)
    return PoliticaIA.objects.create(tenant=tenant, **dados)


class TestGuardrailPoliticaA2A:
    """Enforcement do verificar_a2a no caminho de produção do bridge."""

    def test_sem_politica_bloqueia_fail_closed(self, card):
        resultado = delegar_tarefa(card, "olá")
        assert "erro" in resultado
        assert "bloqueado_por_politica" in resultado["erro"]
        assert resultado["duracao_ms"] == 0

    def test_bloqueio_registra_log_failed(self, card):
        """RN-03/RF-07: bloqueio da política também deixa rastro de auditoria."""
        from a2a_hub.models import A2aDelegationLog

        delegar_tarefa(card, "olá")

        log = A2aDelegationLog.objects.get(agent_card=card)
        assert log.status == "failed"
        assert "bloqueado_por_politica" in log.result_summary

    def test_politica_sem_dominios_bloqueia(self, card, tenant):
        _politica(tenant, a2a_endpoints_permitidos="")
        resultado = delegar_tarefa(card, "olá")
        assert "bloqueado_por_politica" in resultado["erro"]
        assert "Nenhum domínio" in resultado["erro"]

    def test_dominio_fora_da_lista_bloqueia(self, card, tenant):
        _politica(tenant, a2a_endpoints_permitidos="parceiro.example.com")
        resultado = delegar_tarefa(card, "olá")
        assert "bloqueado_por_politica" in resultado["erro"]
        assert "não está na lista" in resultado["erro"]

    def test_auth_none_bloqueado_quando_obrigatoria(self, card, tenant):
        _politica(tenant, a2a_autenticacao_obrigatoria=True)
        resultado = delegar_tarefa(card, "olá")
        assert "bloqueado_por_politica" in resultado["erro"]
        assert "autenticação" in resultado["erro"]

    def test_a2a_desabilitado_bloqueia(self, card, tenant):
        _politica(tenant, a2a_habilitado=False)
        resultado = delegar_tarefa(card, "olá")
        assert "bloqueado_por_politica" in resultado["erro"]
        assert "não está habilitado" in resultado["erro"]

    @patch("httpx.Client")
    def test_politica_liberada_chama_o_bridge(self, MockClient, card, tenant):
        _politica(tenant)
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "jsonrpc": "2.0",
            "id": "1",
            "result": {"task": {"id": "task-1", "status": {"state": "TASK_STATE_COMPLETED"}}},
        }
        MockClient.return_value.__enter__ = MagicMock(return_value=MockClient)
        MockClient.return_value.__exit__ = MagicMock(return_value=False)
        MockClient.post.return_value = mock_resp

        resultado = delegar_tarefa(card, "olá")

        assert MockClient.called, "com política liberada o HTTP deve ser chamado"
        assert "resultado" in resultado
        assert resultado["resultado"]["task_id"] == "task-1"

    @patch("httpx.Client")
    def test_bloqueio_ocorre_antes_do_http(self, MockClient, card):
        """Fail-closed: nenhum pacote sai quando a política bloqueia."""
        delegar_tarefa(card, "olá")
        assert not MockClient.called
