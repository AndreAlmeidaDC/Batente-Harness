# TRACE: 008-alta-coesao-baixo-acoplamento | Item 31: empresa A não lê nem altera conector MCP da empresa B. | sha256:c6cddf41
"""Item 31: empresa A não lê nem altera conector MCP da empresa B.

Matriz de rotas com <id> de `mcp_hub`: detalhe, edição, toggle e
desinstalação — todas precisam devolver 404 sem efeito colateral.
"""

import pytest
from django.urls import reverse

from mcp_hub.models import McpServerConnector


def _connector_da_b(duas_empresas) -> McpServerConnector:
    return McpServerConnector.objects.create(
        tenant=duas_empresas.b.tenant,
        department=duas_empresas.b.departamento,
        name="MCP da B",
        transport_type="SSE",
        endpoint_url="https://mcp.exemplo.com/sse",
    )


@pytest.mark.django_db
def test_mcp_detalhe_de_outro_tenant_retorna_404(duas_empresas):
    connector_b = _connector_da_b(duas_empresas)
    url = reverse("mcp_hub:mcp_detalhe", args=[connector_b.id])
    assert duas_empresas.a.cliente.get(url).status_code == 404


@pytest.mark.django_db
def test_mcp_editar_de_outro_tenant_retorna_404(duas_empresas):
    connector_b = _connector_da_b(duas_empresas)
    url = reverse("mcp_hub:mcp_editar", args=[connector_b.id])
    assert duas_empresas.a.cliente.get(url).status_code == 404


@pytest.mark.django_db
def test_mcp_toggle_post_de_outro_tenant_retorna_404_e_nao_altera(duas_empresas):
    connector_b = _connector_da_b(duas_empresas)
    url = reverse("mcp_hub:mcp_toggle", args=[connector_b.id])
    resp = duas_empresas.a.cliente.post(url)
    assert resp.status_code == 404
    connector_b.refresh_from_db()
    assert connector_b.is_active is True


@pytest.mark.django_db
def test_mcp_desinstalar_post_de_outro_tenant_retorna_404_e_nao_deleta(duas_empresas):
    connector_b = _connector_da_b(duas_empresas)
    url = reverse("mcp_hub:mcp_desinstalar", args=[connector_b.id])
    resp = duas_empresas.a.cliente.post(url)
    assert resp.status_code == 404
    assert McpServerConnector.objects.filter(pk=connector_b.pk).exists()
