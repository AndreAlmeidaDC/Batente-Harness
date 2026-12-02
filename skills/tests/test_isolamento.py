# TRACE: 008-alta-coesao-baixo-acoplamento | Item 31: empresa A não lê nem altera skills da empresa B. | sha256:b34030a6
"""Item 31: empresa A não lê nem altera skills da empresa B.

Matriz de rotas com <id> de `skills`: detalhe, editar (GET/POST), excluir
e toggle do vínculo — todas precisam devolver 404 sem efeito colateral.
"""

import pytest
from django.urls import reverse

from agente_runtime.models import AgentTemplate
from skills.models import AgentSkill, Skill


def _skill_da_b(duas_empresas) -> Skill:
    return Skill.objects.create(
        tenant=duas_empresas.b.tenant,
        department=duas_empresas.b.departamento,
        nome="Skill da B",
        skill_markdown="# Skill da B",
    )


@pytest.mark.django_db
def test_skill_detalhe_de_outro_tenant_retorna_404(duas_empresas):
    skill_b = _skill_da_b(duas_empresas)
    resp = duas_empresas.a.cliente.get(reverse("skills:skill_detalhe", args=[skill_b.id]))
    assert resp.status_code == 404


@pytest.mark.django_db
def test_skill_editar_get_e_post_de_outro_tenant_retornam_404(duas_empresas):
    skill_b = _skill_da_b(duas_empresas)
    url = reverse("skills:skill_editar", args=[skill_b.id])
    assert duas_empresas.a.cliente.get(url).status_code == 404

    resp = duas_empresas.a.cliente.post(
        url,
        {"nome": "Hackeada", "categoria": "custom", "skill_markdown": "# x"},
    )
    assert resp.status_code == 404
    skill_b.refresh_from_db()
    assert skill_b.nome == "Skill da B"


@pytest.mark.django_db
def test_skill_excluir_post_de_outro_tenant_retorna_404_e_nao_deleta(duas_empresas):
    skill_b = _skill_da_b(duas_empresas)
    resp = duas_empresas.a.cliente.post(reverse("skills:skill_excluir", args=[skill_b.id]))
    assert resp.status_code == 404
    assert Skill.objects.filter(pk=skill_b.pk).exists()


@pytest.mark.django_db
def test_toggle_vinculo_de_outro_tenant_retorna_404_e_nao_altera(duas_empresas):
    skill_b = _skill_da_b(duas_empresas)
    template_b = AgentTemplate.objects.create(
        name="Agente B", department=duas_empresas.b.departamento
    )
    link = AgentSkill.objects.create(agent_template=template_b, skill=skill_b, ativa=True)

    resp = duas_empresas.a.cliente.post(reverse("skills:skill_toggle_ativa", args=[link.id]))
    assert resp.status_code == 404
    link.refresh_from_db()
    assert link.ativa is True
