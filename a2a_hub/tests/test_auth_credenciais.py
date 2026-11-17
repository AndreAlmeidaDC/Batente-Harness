# TRACE: 008-alta-coesao-baixo-acoplamento | Testes da credencial A2A via Vault (T137). | sha256:28ea9161
"""Testes da credencial A2A via Vault (T137).

Cobrem: headers resolvidos pelo Vault, fail-closed sem/ref-inválida,
rejeição de plaintext no form e gravação da chave pela view.
"""

import pytest
from django.test import Client, override_settings
from django.urls import reverse

from a2a_hub.forms import A2aAgentCardForm
from a2a_hub.models import A2aAgentCard
from a2a_hub.services.bridge import _auth_headers
from mcp_hub.services.credentials import credential_service
from multi_tenant.models import Department, Tenant


@pytest.fixture(autouse=True)
def _vault_mock():
    """Vault ativo (mock) para gravar/recuperar as credenciais do teste."""
    with override_settings(VAULT_MODE="mock", SETTINGS_MODULE="harness_base_pme.settings.dev"):
        yield


@pytest.fixture
def tenant(db):
    return Tenant.objects.create(name="Tenant A2A Vault")


@pytest.fixture
def department(db, tenant):
    return Department.objects.create(tenant=tenant, name="Depto Teste")


@pytest.fixture
def agent_card(db, tenant, department):
    return A2aAgentCard.objects.create(
        tenant=tenant,
        department=department,
        nome="Agente Vautest",
        card_type="local",
        endpoint_url="http://localhost:9999/a2a",
        auth_type="api_key",
        auth_config={"header": "X-Key"},
    )


def _guardar_ref(card, valor):
    ref = credential_service.salvar_credencial(
        tenant_id=str(card.tenant_id),
        preset_nome=f"a2a_{card.pk}",
        campo_nome="key",
        valor=valor,
    )
    card.auth_config = {**card.auth_config, "vault_ref": ref}
    card.save(update_fields=["auth_config"])
    return ref


def test_auth_headers_api_key_via_vault(agent_card):
    _guardar_ref(agent_card, "segredo-123")
    assert _auth_headers(agent_card) == {"X-Key": "segredo-123"}


def test_auth_headers_bearer_via_vault(agent_card):
    agent_card.auth_type = "bearer"
    _guardar_ref(agent_card, "token-abc")
    assert _auth_headers(agent_card) == {"Authorization": "Bearer token-abc"}


def test_auth_headers_fail_closed_sem_ref(agent_card):
    assert _auth_headers(agent_card) == {}


def test_auth_headers_ref_invalida_retorna_vazio(agent_card):
    agent_card.auth_config = {"header": "X-Key", "vault_ref": "t:p:naoexiste"}
    agent_card.save(update_fields=["auth_config"])
    assert _auth_headers(agent_card) == {}


def test_auth_headers_ignora_caminho_plaintext(agent_card):
    agent_card.auth_config = {"header": "X-Key", "key": "legado-plaintext"}
    agent_card.save(update_fields=["auth_config"])
    assert _auth_headers(agent_card) == {}


def test_auth_headers_auth_none_retorna_vazio(agent_card):
    _guardar_ref(agent_card, "segredo-123")
    agent_card.auth_type = "none"
    assert _auth_headers(agent_card) == {}


def test_form_rejeita_key_plaintext():
    form = A2aAgentCardForm(
        data={
            "nome": "Agente",
            "card_type": "local",
            "endpoint_url": "http://localhost:8888/a2a",
            "auth_type": "api_key",
            "auth_config": '{"header": "X-Key", "key": "vazando"}',
            "version": "1.0",
        }
    )
    assert not form.is_valid()
    assert "auth_config" in form.errors


@pytest.mark.django_db
def test_view_grava_chave_no_vault_sem_plaintext(db, tenant, department):
    from django.contrib.auth.models import User

    from multi_tenant.models import Employee

    usuario = User.objects.create_user(username="sup_vault", password="test123")
    Employee.objects.create(user=usuario, department=department, is_department_admin=True)
    client = Client()
    client.force_login(usuario)

    resp = client.post(
        reverse("a2a_hub:a2a_novo"),
        {
            "nome": "Agente Com Chave",
            "card_type": "local",
            "endpoint_url": "http://localhost:8888/a2a",
            "auth_type": "api_key",
            "auth_config": '{"header": "X-Key"}',
            "version": "1.0",
            "api_key": "segredo-novo-123",
        },
    )
    assert resp.status_code == 302

    card = A2aAgentCard.objects.get(nome="Agente Com Chave")
    assert "key" not in card.auth_config
    ref = card.auth_config["vault_ref"]
    assert credential_service.obter_credencial(ref) == "segredo-novo-123"
    assert _auth_headers(card) == {"X-Key": "segredo-novo-123"}
