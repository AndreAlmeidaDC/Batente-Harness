# TRACE: 008-alta-coesao-baixo-acoplamento | Testes do Wizard Creator de Skills (3 passos). | sha256:ce0a03ff
"""Testes do Wizard Creator de Skills (3 passos).

Verifica que:
- Wizard renderiza
- Gera SKILL.md automaticamente
- Analise roda
- Cria skill no banco
"""

import pytest
from django.contrib.auth.models import User
from django.test import Client
from django.urls import reverse

from multi_tenant.models import Department, Employee, Tenant
from skills.models import Skill


@pytest.fixture
def tenant(db):
    return Tenant.objects.create(name="Empresa Teste")


@pytest.fixture
def department(tenant):
    return Department.objects.create(name="TI", tenant=tenant)


@pytest.fixture
def admin_client(department, tenant):
    # Política ativa com skills habilitadas (guardrail fail-closed da política).
    from interface_no_code.models import PoliticaIA

    PoliticaIA.objects.create(
        tenant=tenant,
        versao=1,
        ativo=True,
        skill_habilitada=True,
    )
    client = Client()
    user = User.objects.create_user(username="skill_wiz", password="skill123", is_staff=True)
    Employee.objects.create(user=user, department=department, is_tenant_admin=True)
    client.force_login(user)
    return client


class TestSkillWizardRenderiza:
    """T074: Wizard deve renderizar."""

    def test_step1(self, admin_client):
        response = admin_client.get(reverse("skills:skill_nova"))
        assert response.status_code == 200
        assert "skills/skill_wizard.html" in [t.name for t in response.templates]


class TestSkillWizardFluxo:
    """T075: Fluxo completo do wizard."""

    def test_step1_gera_preview(self, admin_client, tenant):
        data = {"step": "1", "nome": "Minha Skill", "descricao": "Uma skill de teste"}
        response = admin_client.post(reverse("skills:skill_nova"), data)
        assert response.status_code == 200
        assert "preview" in response.context
        assert "Minha Skill" in response.context["preview"]

    def test_step3_cria_skill(self, admin_client, tenant):
        session = admin_client.session
        session["skill_preview"] = {
            "nome": "Skill Criada",
            "descricao": "Teste",
            "markdown": "---\nname: Skill Criada\n---\n\n# Skill Criada\n\nConteudo aqui.",
        }
        session.save()
        data = {
            "step": "3",
            "nome": "Skill Criada",
            "skill_markdown": "---\nname: Skill Criada\n---\n\n# Skill Criada\n\nConteudo aqui.",
        }
        response = admin_client.post(reverse("skills:skill_nova"), data)
        assert response.status_code == 302
        assert Skill.objects.filter(nome="Skill Criada").exists()
