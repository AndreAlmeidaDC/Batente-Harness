# TRACE: 008-alta-coesao-baixo-acoplamento | Item 31: empresa A não lê nem altera ativação de plugin da empresa B. | sha256:270e701e
"""Item 31: empresa A não lê nem altera ativação de plugin da empresa B.

Matriz de rotas com <id> de `plugin`: detalhe, toggle e desativação —
todas precisam devolver 404 sem efeito colateral.
"""

import pytest
from django.urls import reverse

from plugin.models import PluginActivation


def _ativacao_da_b(duas_empresas) -> PluginActivation:
    return PluginActivation.objects.create(
        tenant=duas_empresas.b.tenant,
        department=duas_empresas.b.departamento,
        name="Plugin da B",
    )


@pytest.mark.django_db
def test_plugin_detalhe_de_outro_tenant_retorna_404(duas_empresas):
    ativacao_b = _ativacao_da_b(duas_empresas)
    url = reverse("plugin:plugin_detalhe", args=[ativacao_b.id])
    assert duas_empresas.a.cliente.get(url).status_code == 404


@pytest.mark.django_db
def test_plugin_toggle_post_de_outro_tenant_retorna_404_e_nao_altera(duas_empresas):
    ativacao_b = _ativacao_da_b(duas_empresas)
    antes = ativacao_b.is_active
    url = reverse("plugin:plugin_toggle", args=[ativacao_b.id])
    resp = duas_empresas.a.cliente.post(url)
    assert resp.status_code == 404
    ativacao_b.refresh_from_db()
    assert ativacao_b.is_active is antes


@pytest.mark.django_db
def test_plugin_desativar_post_de_outro_tenant_retorna_404_e_nao_deleta(duas_empresas):
    ativacao_b = _ativacao_da_b(duas_empresas)
    url = reverse("plugin:plugin_desativar", args=[ativacao_b.id])
    resp = duas_empresas.a.cliente.post(url)
    assert resp.status_code == 404
    assert PluginActivation.objects.filter(pk=ativacao_b.pk).exists()
