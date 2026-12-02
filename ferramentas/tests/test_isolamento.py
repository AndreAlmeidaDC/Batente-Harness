# TRACE: 008-alta-coesao-baixo-acoplamento | Item 31: empresa A não lê nem altera tool REST da empresa B. | sha256:f038bbf3
"""Item 31: empresa A não lê nem altera tool REST da empresa B.

Matriz de rotas com <id> de `ferramentas`: detalhe, edição, toggle e
deleção — todas precisam devolver 404 sem efeito colateral.
"""

import pytest
from django.urls import reverse

from ferramentas.models import RestToolConfig


def _tool_da_b(duas_empresas) -> RestToolConfig:
    return RestToolConfig.objects.create(
        tenant=duas_empresas.b.tenant,
        nome="Tool da B",
        method="GET",
        url="https://httpbin.org/get",
        auth_type="none",
    )


@pytest.mark.django_db
def test_ferramenta_detalhe_de_outro_tenant_retorna_404(duas_empresas):
    tool_b = _tool_da_b(duas_empresas)
    url = reverse("ferramentas:ferramenta_detalhe", args=[tool_b.id])
    assert duas_empresas.a.cliente.get(url).status_code == 404


@pytest.mark.django_db
def test_ferramenta_editar_de_outro_tenant_retorna_404(duas_empresas):
    tool_b = _tool_da_b(duas_empresas)
    url = reverse("ferramentas:ferramenta_editar", args=[tool_b.id])
    assert duas_empresas.a.cliente.get(url).status_code == 404


@pytest.mark.django_db
def test_ferramenta_toggle_post_de_outro_tenant_retorna_404_e_nao_altera(duas_empresas):
    tool_b = _tool_da_b(duas_empresas)
    antes = tool_b.is_active
    url = reverse("ferramentas:ferramenta_toggle", args=[tool_b.id])
    resp = duas_empresas.a.cliente.post(url)
    assert resp.status_code == 404
    tool_b.refresh_from_db()
    assert tool_b.is_active is antes


@pytest.mark.django_db
def test_ferramenta_deletar_post_de_outro_tenant_retorna_404_e_nao_deleta(duas_empresas):
    tool_b = _tool_da_b(duas_empresas)
    url = reverse("ferramentas:ferramenta_deletar", args=[tool_b.id])
    resp = duas_empresas.a.cliente.post(url)
    assert resp.status_code == 404
    assert RestToolConfig.objects.filter(pk=tool_b.pk).exists()
