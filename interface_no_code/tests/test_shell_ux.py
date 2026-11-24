# TRACE: 008-alta-coesao-baixo-acoplamento | Testes funcionais do shell da interface (S1 - Shell e prontidão). | sha256:67dc2a48
# TRACE: S1-shell-prontidao | Testes funcionais do shell redesenhado (O1). | sha256:pending
"""Testes funcionais do shell da interface (S1 - Shell e prontidão).

Garante que a refatoração de UX preserva navegação, permissões, contexto
da Empresa, mensagens e interações essenciais do shell.
"""

from __future__ import annotations

import pytest
from django.contrib.auth.models import User
from django.test import Client
from django.urls import reverse

from interface_no_code.models import PoliticaIA
from multi_tenant.models import Department, Employee, Tenant


@pytest.fixture
def tenant(db):
    tenant = Tenant.objects.create(name="Empresa Alfa")
    PoliticaIA.objects.create(tenant=tenant, ativo=True, versao=1)
    return tenant


@pytest.fixture
def department(tenant):
    return Department.objects.create(name="Matriz", tenant=tenant)


@pytest.fixture
def tenant_admin_client(department):
    client = Client()
    user = User.objects.create_user(
        username="admin_shell", password="senha-forte-123", is_staff=False
    )
    Employee.objects.create(user=user, department=department, is_tenant_admin=True)
    client.force_login(user)
    return client, user


@pytest.fixture
def colaborador_client(department):
    client = Client()
    user = User.objects.create_user(username="colab_shell", password="senha-forte-123")
    Employee.objects.create(
        user=user,
        department=department,
        is_tenant_admin=False,
        is_department_admin=False,
    )
    client.force_login(user)
    return client, user


@pytest.fixture
def supervisor_client(department):
    client = Client()
    user = User.objects.create_user(username="sup_shell", password="senha-forte-123")
    Employee.objects.create(
        user=user,
        department=department,
        is_tenant_admin=False,
        is_department_admin=True,
    )
    client.force_login(user)
    return client, user


def _html(response) -> str:
    return response.content.decode("utf-8")


class TestShellNavegacaoTenantAdmin:
    def test_home_renderiza_shell_autenticado(self, tenant_admin_client, tenant):
        client, _ = tenant_admin_client
        resp = client.get(reverse("interface_no_code:home"))
        assert resp.status_code == 200
        html = _html(resp)
        assert "Empresa Alfa" in html
        assert 'href="{}"'.format(reverse("interface_no_code:home")) in html
        assert 'href="{}"'.format(reverse("interface_no_code:chat_agente")) in html
        assert 'href="{}"'.format(reverse("interface_no_code:inbox_aprovacao")) in html
        assert 'href="{}"'.format(reverse("logout")) in html

    def test_links_gestao_visiveis_para_admin(self, tenant_admin_client):
        client, _ = tenant_admin_client
        resp = client.get(reverse("interface_no_code:home"))
        assert resp.status_code == 200
        html = _html(resp)
        for namespace, url_name in [
            ("interface_no_code", "equipe_organograma"),
            ("interface_no_code", "designer"),
            ("interface_no_code", "conhecimento"),
            ("mcp_hub", "mcp_lista"),
            ("a2a_hub", "a2a_lista"),
            ("plugin", "plugin_lista"),
            ("ferramentas", "lista"),
            ("skills", "skill_lista"),
            ("interface_no_code", "painel_custos"),
            ("interface_no_code", "compresa_portal"),
            ("interface_no_code", "governanca"),
            ("interface_no_code", "politica_ia_detalhe"),
            ("auditoria", "dashboard"),
            ("interface_no_code", "configuracoes"),
        ]:
            url = reverse(f"{namespace}:{url_name}")
            assert f'href="{url}"' in html, f"link ausente para {namespace}:{url_name}"

    def test_controles_globais_presentes(self, tenant_admin_client):
        client, _ = tenant_admin_client
        resp = client.get(reverse("interface_no_code:home"))
        assert resp.status_code == 200
        html = _html(resp)
        assert 'id="mobile-sidebar-toggle"' in html
        assert 'id="mobile-sidebar"' in html
        assert 'id="mobile-sidebar-close"' in html
        assert 'href="{}"'.format(reverse("logout")) in html


class TestShellPermissoes:
    def test_colaborador_nao_ve_links_admin_na_navegacao(self, colaborador_client):
        client, _ = colaborador_client
        resp = client.get(reverse("interface_no_code:home"))
        assert resp.status_code == 200
        html = _html(resp)
        assert 'href="{}"'.format(reverse("interface_no_code:home")) in html
        assert 'href="{}"'.format(reverse("interface_no_code:chat_agente")) in html
        assert 'href="{}"'.format(reverse("interface_no_code:inbox_aprovacao")) in html
        assert 'href="{}"'.format(reverse("interface_no_code:equipe_organograma")) not in html
        assert 'href="{}"'.format(reverse("interface_no_code:governanca")) not in html
        assert 'href="{}"'.format(reverse("interface_no_code:politica_ia_detalhe")) not in html
        assert 'href="{}"'.format(reverse("auditoria:dashboard")) not in html
        # link de Configurações na sidebar é restrito a tenant admin;
        # atalho global de configurações no header pode existir para todos.

    def test_superuser_ve_link_super_admin(self, db):
        tenant = Tenant.objects.create(name="Empresa Super")
        PoliticaIA.objects.create(tenant=tenant, ativo=True, versao=1)
        dept = Department.objects.create(name="Matriz", tenant=tenant)
        user = User.objects.create_superuser(
            username="super_shell", password="senha-forte-123", email=""
        )
        Employee.objects.create(user=user, department=dept, is_tenant_admin=True)
        client = Client()
        client.force_login(user)
        resp = client.get(reverse("interface_no_code:home"))
        assert resp.status_code == 200
        html = _html(resp)
        assert 'href="{}"'.format(reverse("super_admin:portal")) in html


class TestShellMensagensEBlocos:
    def test_bloco_conteudo_publico_para_anonimo(self, db):
        client = Client()
        resp = client.get(reverse("login"))
        assert resp.status_code == 200
        html = _html(resp)
        assert "csrfmiddlewaretoken" in html.lower()
