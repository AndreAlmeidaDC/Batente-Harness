# TRACE: 008-alta-coesao-baixo-acoplamento | Testes da T134 no bridge A2A: endpoints de metadata são bloqueados. | sha256:00c2c4c5
"""Testes da T134 no bridge A2A: endpoints de metadata são bloqueados."""

import pytest

from a2a_hub.models import A2aAgentCard
from a2a_hub.services.bridge import delegar_tarefa


@pytest.fixture
def card_metadata(db):
    from multi_tenant.models import Department, Tenant

    tenant = Tenant.objects.create(name="Tenant Egress A2A")
    depto = Department.objects.create(tenant=tenant, name="TI")
    # Política libera os dois endpoints para isolar o teste no filtro de
    # egress (a política roda antes do egress no bridge).
    from interface_no_code.models import PoliticaIA

    PoliticaIA.objects.create(
        tenant=tenant,
        versao=1,
        ativo=True,
        a2a_habilitado=True,
        a2a_autenticacao_obrigatoria=False,
        a2a_endpoints_permitidos="localhost,169.254.169.254",
    )
    return A2aAgentCard.objects.create(
        tenant=tenant,
        department=depto,
        nome="Agente Metadata",
        card_type="externa",
        endpoint_url="http://169.254.169.254/a2a",
    )


def test_delegar_bloqueia_endpoint_metadata(card_metadata):
    resultado = delegar_tarefa(card_metadata, "Ola!")
    assert "erro" in resultado
    assert "link-local" in resultado["erro"]


def test_delegar_nao_barra_endpoint_local(card_metadata):
    """A2A aceita LAN/loopback: só metadata/link-local é bloqueado (T134)."""
    card_metadata.endpoint_url = "http://localhost:9999/a2a"
    card_metadata.save(update_fields=["endpoint_url"])
    resultado = delegar_tarefa(card_metadata, "Ola!")
    assert "link-local" not in str(resultado)
