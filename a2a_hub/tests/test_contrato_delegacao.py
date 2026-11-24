# TRACE: 008-alta-coesao-baixo-acoplamento | Testes do contrato de resposta da delegação A2A (T150). | sha256:85f206ad
"""Testes do contrato de resposta da delegação A2A (T150).

Cobertura:
- ``_extrair_conteudo_a2a`` (status.message, artifacts, sem conteúdo)
- ``delegar_tarefa`` preserva ``content``, expõe falha da task e erro JSON-RPC

Nenhum teste roda nesta etapa — validação conjunta ao final.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from a2a_hub.models import A2aAgentCard
from a2a_hub.services.bridge import _extrair_conteudo_a2a, delegar_tarefa
from multi_tenant.models import Department, Tenant


@pytest.fixture
def card(db):
    tenant = Tenant.objects.create(name="PME A2A")
    depto = Department.objects.create(tenant=tenant, name="Integrações")
    # Política ativa liberando A2A (guardrail do bridge é fail-closed).
    from interface_no_code.models import PoliticaIA

    PoliticaIA.objects.create(
        tenant=tenant,
        versao=1,
        ativo=True,
        a2a_habilitado=True,
        a2a_autenticacao_obrigatoria=False,
        a2a_endpoints_permitidos="localhost",
    )
    return A2aAgentCard.objects.create(
        tenant=tenant,
        department=depto,
        nome="Agente Remoto",
        card_type="local",
        endpoint_url="http://localhost:9999/a2a",
    )


def _resposta(payload: dict) -> MagicMock:
    resp = MagicMock()
    resp.status_code = 200
    resp.json.return_value = payload
    return resp


def _montar_client(mock_client, resp) -> None:
    mock_client.return_value.__enter__ = MagicMock(return_value=mock_client)
    mock_client.return_value.__exit__ = MagicMock(return_value=False)
    mock_client.post.return_value = resp


class TestExtrairConteudoA2a:
    """Extração do texto de resposta da task (status.message + artifacts)."""

    def test_status_message(self):
        task = {
            "status": {
                "state": "completed",
                "message": {"role": "agent", "parts": [{"text": "resposta remota"}]},
            }
        }
        assert _extrair_conteudo_a2a(task) == "resposta remota"

    def test_artifacts(self):
        task = {
            "artifacts": [
                {"parts": [{"text": "linha 1"}, {"text": "linha 2"}]},
                {"parts": [{"type": "data", "data": {}}]},
            ]
        }
        assert _extrair_conteudo_a2a(task) == "linha 1\nlinha 2"

    def test_message_e_artifacts_concatenados(self):
        task = {
            "status": {"message": {"parts": [{"text": "intro"}]}},
            "artifacts": [{"parts": [{"text": "corpo"}]}],
        }
        assert _extrair_conteudo_a2a(task) == "intro\ncorpo"

    def test_sem_conteudo_retorna_vazio(self):
        assert _extrair_conteudo_a2a({"status": {"state": "completed"}}) == ""
        assert _extrair_conteudo_a2a({}) == ""
        assert _extrair_conteudo_a2a(None) == ""


class TestDelegarTarefaContrato:
    """Contrato de retorno: content preservado, falha e JSON-RPC expostos."""

    @patch("httpx.Client")
    def test_content_preservado_no_resultado(self, mock_client, card):
        _montar_client(
            mock_client,
            _resposta(
                {
                    "jsonrpc": "2.0",
                    "id": "1",
                    "result": {
                        "task": {
                            "id": "task-77",
                            "status": {
                                "state": "TASK_STATE_COMPLETED",
                                "message": {"parts": [{"text": "conteúdo da task"}]},
                            },
                        }
                    },
                }
            ),
        )
        result = delegar_tarefa(card, "olá")
        assert result["resultado"]["task_id"] == "task-77"
        assert result["resultado"]["content"] == "conteúdo da task"
        assert "erro" not in result

    @patch("httpx.Client")
    def test_task_falha_expor_erro_e_conteudo(self, mock_client, card):
        _montar_client(
            mock_client,
            _resposta(
                {
                    "jsonrpc": "2.0",
                    "id": "1",
                    "result": {
                        "task": {
                            "id": "task-88",
                            "status": {
                                "state": "failed",
                                "message": {"parts": [{"text": "motivo da falha"}]},
                            },
                        }
                    },
                }
            ),
        )
        result = delegar_tarefa(card, "olá")
        assert "erro" in result
        assert result["resultado"]["content"] == "motivo da falha"
        assert result["resultado"]["status"] == "failed"

    @patch("httpx.Client")
    def test_erro_jsonrpc_nao_vira_sucesso(self, mock_client, card):
        _montar_client(
            mock_client,
            _resposta(
                {
                    "jsonrpc": "2.0",
                    "id": "1",
                    "error": {"code": -32600, "message": "Requisição inválida"},
                }
            ),
        )
        result = delegar_tarefa(card, "olá")
        assert "erro" in result
        assert "JSON-RPC" in result["erro"]
        assert "Requisição inválida" in result["erro"]
        assert "resultado" not in result

    @patch("httpx.Client")
    def test_task_sem_resposta_tem_content_vazio(self, mock_client, card):
        _montar_client(
            mock_client,
            _resposta(
                {
                    "jsonrpc": "2.0",
                    "id": "1",
                    "result": {"task": {"id": "task-99", "status": {"state": "completed"}}},
                }
            ),
        )
        result = delegar_tarefa(card, "olá")
        assert result["resultado"]["content"] == ""
