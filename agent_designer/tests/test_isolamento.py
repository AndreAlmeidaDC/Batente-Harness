# TRACE: 008-alta-coesao-baixo-acoplamento | Item 31: empresa A não lê nem edita agente da empresa B. | sha256:040c9d1d
"""Item 31: empresa A não lê nem edita agente da empresa B.

Matriz de rotas com <id> de `agent_designer`: edição, compilação, agenda,
auditoria, chat de teste e ciclo de vida — todas precisam devolver 404.
"""

import pytest
from django.urls import reverse

from agente_runtime.models import AgentTemplate


def _template_da_b(duas_empresas) -> AgentTemplate:
    return AgentTemplate.objects.create(
        name="Agente B",
        department=duas_empresas.b.departamento,
    )


@pytest.mark.django_db
def test_editar_agente_de_outro_tenant_retorna_404(duas_empresas):
    template_b = _template_da_b(duas_empresas)
    url = reverse("interface_no_code:editar_agente", args=[template_b.id])
    assert duas_empresas.a.cliente.get(url).status_code == 404


@pytest.mark.django_db
def test_compilar_skill_post_de_outro_tenant_retorna_404(duas_empresas):
    template_b = _template_da_b(duas_empresas)
    url = reverse("interface_no_code:compilar_skill", args=[template_b.id])
    resp = duas_empresas.a.cliente.post(url, {"skill_markdown": "# Hack"})
    assert resp.status_code == 404


@pytest.mark.django_db
def test_agendamentos_de_outro_tenant_retornam_404(duas_empresas):
    template_b = _template_da_b(duas_empresas)
    url = reverse("interface_no_code:agendamentos_agente", args=[template_b.id])
    assert duas_empresas.a.cliente.get(url).status_code == 404


@pytest.mark.django_db
def test_auditoria_de_outro_tenant_retorna_404(duas_empresas):
    template_b = _template_da_b(duas_empresas)
    url = reverse("interface_no_code:auditoria_agente", args=[template_b.id])
    assert duas_empresas.a.cliente.get(url).status_code == 404


@pytest.mark.django_db
def test_chat_teste_post_de_outro_tenant_retorna_404(duas_empresas):
    template_b = _template_da_b(duas_empresas)
    url = reverse("interface_no_code:chat_teste", args=[template_b.id])
    resp = duas_empresas.a.cliente.post(url, {"mensagem": "oi"})
    assert resp.status_code == 404


@pytest.mark.django_db
def test_status_agente_post_de_outro_tenant_retorna_404(duas_empresas):
    template_b = _template_da_b(duas_empresas)
    url = reverse("interface_no_code:status_agente", args=[template_b.id, "ativar"])
    resp = duas_empresas.a.cliente.post(url)
    assert resp.status_code == 404
    template_b.refresh_from_db()
    assert template_b.life_status == "PRONTO"
