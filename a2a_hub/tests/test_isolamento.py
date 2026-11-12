# TRACE: 008-alta-coesao-baixo-acoplamento | Item 31: empresa A não lê nem altera Agent Card A2A da empresa B. | sha256:8b275519
"""Item 31: empresa A não lê nem altera Agent Card A2A da empresa B.

Matriz de rotas com <id> de `a2a_hub`: detalhe, edição, toggle e teste de
conexão — todas precisam devolver 404 sem efeito colateral.
"""

import pytest
from django.urls import reverse

from a2a_hub.models import A2aAgentCard


def _card_da_b(duas_empresas) -> A2aAgentCard:
    return A2aAgentCard.objects.create(
        tenant=duas_empresas.b.tenant,
        department=duas_empresas.b.departamento,
        nome="Agente A2A da B",
    )


@pytest.mark.django_db
def test_a2a_detalhe_de_outro_tenant_retorna_404(duas_empresas):
    card_b = _card_da_b(duas_empresas)
    url = reverse("a2a_hub:a2a_detalhe", args=[card_b.id])
    assert duas_empresas.a.cliente.get(url).status_code == 404


@pytest.mark.django_db
def test_a2a_editar_de_outro_tenant_retorna_404(duas_empresas):
    card_b = _card_da_b(duas_empresas)
    url = reverse("a2a_hub:a2a_editar", args=[card_b.id])
    assert duas_empresas.a.cliente.get(url).status_code == 404


@pytest.mark.django_db
def test_a2a_toggle_post_de_outro_tenant_retorna_404_e_nao_altera(duas_empresas):
    card_b = _card_da_b(duas_empresas)
    antes = card_b.is_active
    url = reverse("a2a_hub:a2a_toggle", args=[card_b.id])
    resp = duas_empresas.a.cliente.post(url)
    assert resp.status_code == 404
    card_b.refresh_from_db()
    assert card_b.is_active is antes


@pytest.mark.django_db
def test_a2a_testar_post_de_outro_tenant_retorna_404(duas_empresas):
    card_b = _card_da_b(duas_empresas)
    url = reverse("a2a_hub:a2a_testar", args=[card_b.id])
    resp = duas_empresas.a.cliente.post(url)
    assert resp.status_code == 404
