# TRACE: 008-alta-coesao-baixo-acoplamento | Testes de T108: Endpoint AJAX de status do chat. | sha256:f2fce67b
"""Testes de T108: Endpoint AJAX de status do chat.

Verifica que /chat/<id>/ajax/ retorna JSON com live_status
para polling do frontend.
"""

import json

import pytest
from django.test import Client

from agente_runtime.models import AgentSession, AgentTemplate
from multi_tenant.models import Department, Employee, Tenant


@pytest.fixture
def cliente_autenticado(db):
    """Cria cliente autenticado com tenant e agente."""
    tenant = Tenant.objects.create(name="AJAX Teste", active_plan_status="ACTIVE")
    dept = Department.objects.create(tenant=tenant, name="TI")
    from django.contrib.auth.models import User

    user = User.objects.create_user(username="ajax_test", password="x")
    emp = Employee.objects.create(user=user, department=dept)
    agente = AgentTemplate.objects.create(
        department=dept,
        name="Agente AJAX",
        persona_prompt="Voce e um assistente.",
    )
    client = Client()
    client.force_login(user)
    return client, tenant, dept, emp, agente


def _sessao(cliente_autenticado):
    """Cria uma sessao para testes."""
    _, _, _, emp, agente = cliente_autenticado
    return AgentSession.objects.create(
        agent_template=agente,
        employee=emp,
        status="RUNNING",
        state_data={
            "live_status": {
                "phase": "llm",
                "steps": [
                    {"seq": 1, "type": "input", "content": "teste"},
                    {"seq": 2, "type": "llm", "content": "Processando", "model": "gpt-4o"},
                ],
            }
        },
    )


def test_chat_ajax_retorna_json(cliente_autenticado):
    """T108: Endpoint /chat/<id>/ajax/ deve retornar JSON."""
    client, _, _, _, _ = cliente_autenticado
    sessao = _sessao(cliente_autenticado)

    response = client.get(
        f"/chat/{sessao.id}/ajax/",
        HTTP_X_REQUESTED_WITH="XMLHttpRequest",
    )

    assert response.status_code == 200
    assert response["Content-Type"] == "application/json"


def test_chat_ajax_contem_live_status(cliente_autenticado):
    """T108: JSON deve conter live_status com phase e steps."""
    client, _, _, _, _ = cliente_autenticado
    sessao = _sessao(cliente_autenticado)

    response = client.get(
        f"/chat/{sessao.id}/ajax/",
        HTTP_X_REQUESTED_WITH="XMLHttpRequest",
    )

    data = json.loads(response.content)
    assert "live_status" in data
    live = data["live_status"]
    assert "phase" in live
    assert "steps" in live
    assert live["phase"] == "llm"
    assert len(live["steps"]) == 2


def test_chat_ajax_contem_status_sessao(cliente_autenticado):
    """T108: JSON deve conter status da sessao."""
    client, _, _, _, _ = cliente_autenticado
    sessao = _sessao(cliente_autenticado)

    response = client.get(
        f"/chat/{sessao.id}/ajax/",
        HTTP_X_REQUESTED_WITH="XMLHttpRequest",
    )

    data = json.loads(response.content)
    assert "status" in data
    assert data["status"] == "RUNNING"


def test_chat_ajax_sessao_inexistente_retorna_404(cliente_autenticado):
    """T108: Sessao inexistente deve retornar 404."""
    import uuid

    client, _, _, _, _ = cliente_autenticado

    response = client.get(
        f"/chat/{uuid.uuid4()}/ajax/",
        HTTP_X_REQUESTED_WITH="XMLHttpRequest",
    )

    assert response.status_code == 404


def test_chat_ajax_sem_ajax_header_retorna_200(cliente_autenticado):
    """T108: Requisicao sem X-Requested-With tambem retorna JSON."""
    client, _, _, _, _ = cliente_autenticado
    sessao = _sessao(cliente_autenticado)

    response = client.get(f"/chat/{sessao.id}/ajax/")

    assert response.status_code == 200
    data = json.loads(response.content)
    assert "live_status" in data
