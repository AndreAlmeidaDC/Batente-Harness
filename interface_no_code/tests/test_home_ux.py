# TRACE: 008-alta-coesao-baixo-acoplamento | Testes funcionais da Home (S3 - Início, O3). | sha256:3aaa6e6e
# TRACE: S3-inicio | Testes funcionais do redesign da Home/Início (O3). | sha256:pending
"""Testes funcionais da Home (S3 - Início, O3).

Valida prontidão, atalhos, fila "precisa de você", estados e contagens.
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
    t = Tenant.objects.create(name="Empresa Início", active_plan_status="ACTIVE")
    PoliticaIA.objects.create(tenant=t, ativo=True, versao=1)
    return t


@pytest.fixture
def dept(tenant):
    return Department.objects.create(name="Matriz", tenant=tenant)


@pytest.fixture
def admin_client(dept):
    user = User.objects.create_user(username="admin_home", password="senha-forte-123")
    Employee.objects.create(user=user, department=dept, is_tenant_admin=True)
    client = Client()
    client.force_login(user)
    return client, user


def _html(resp):
    return resp.content.decode("utf-8")


class TestInicioConteudo:
    def test_home_mostra_prontidao_e_empresa(self, admin_client, tenant):
        client, _ = admin_client
        resp = client.get(reverse("interface_no_code:home"))
        assert resp.status_code == 200
        html = _html(resp)
        assert "Empresa Início" in html
        assert "Prontidão" in html or "prontidão" in html

    def test_atalhos_principais_presentes(self, admin_client):
        client, _ = admin_client
        resp = client.get(reverse("interface_no_code:home"))
        html = _html(resp)
        assert reverse("interface_no_code:chat_agente") in html
        assert reverse("interface_no_code:inbox_aprovacao") in html
        assert (
            reverse("interface_no_code:equipe_contratar") in html
            or reverse("interface_no_code:criar_agente_wizard") in html
        )
        assert reverse("interface_no_code:conhecimento") in html

    def test_secao_precisa_de_voce_ou_estado_vazio(self, admin_client):
        client, _ = admin_client
        resp = client.get(reverse("interface_no_code:home"))
        html = _html(resp)
        # seção de atenção/fila presente de forma acionável
        assert (
            "Precisa de você" in html
            or "precisa da sua atenção" in html.lower()
            or "Tudo em dia" in html
            or "Nenhuma pendência" in html
        )

    def test_pendencia_aparece_na_fila(self, admin_client, tenant, dept):
        from multi_tenant.models import ExecutionRequest, MachineInstance, ResourceScope

        client, user = admin_client
        machine = MachineInstance.objects.create(
            tenant=tenant, user=user, instance_key="pc-home-1", name="PC Home"
        )
        scope = ResourceScope.objects.create(
            tenant=tenant,
            name="Arquivo Home",
            scope_type="local",
            resource_id="local-home-1",
            path="/srv/home",
            allowed_departments=[dept.name],
            allowed_actions=["write"],
            allow_read=True,
            allow_write=True,
        )
        ExecutionRequest.objects.create(
            tenant=tenant,
            user=user,
            department=dept,
            machine=machine,
            resource_scope=scope,
            action="write",
            payload={"arquivo": "x.xlsx"},
            status="pending_policy",
            risk_level="high",
            approval_required=True,
        )
        resp = client.get(reverse("interface_no_code:home"))
        html = _html(resp)
        assert "1" in html
        assert "aprovação" in html.lower() or "Aprovação" in html or "Inbox" in html
        assert reverse("interface_no_code:inbox_aprovacao") in html
