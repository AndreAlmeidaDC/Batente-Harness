# TRACE: 008-alta-coesao-baixo-acoplamento | Testes funcionais do Inbox de aprovações (S5 - O3). | sha256:2032fa21
# TRACE: S5-inbox-aprovacoes | Testes funcionais do redesign de Inbox (O3). | sha256:pending
"""Testes funcionais do Inbox de aprovações (S5 - O3).

Garante que o redesign preserva ações de decisão, contexto e estados.
"""

from __future__ import annotations

import pytest
from django.contrib.auth.models import User
from django.test import Client
from django.urls import reverse

from interface_no_code.models import PoliticaIA
from multi_tenant.models import (
    Department,
    Employee,
    ExecutionRequest,
    MachineInstance,
    ResourceScope,
    Tenant,
)


@pytest.fixture
def tenant(db):
    t = Tenant.objects.create(name="Empresa Inbox", active_plan_status="ACTIVE")
    PoliticaIA.objects.create(tenant=t, ativo=True, versao=1)
    return t


@pytest.fixture
def dept(tenant):
    return Department.objects.create(name="Financeiro", tenant=tenant)


@pytest.fixture
def admin_client(dept):
    user = User.objects.create_user(username="admin_inbox", password="senha-forte-123")
    Employee.objects.create(user=user, department=dept, is_tenant_admin=True)
    client = Client()
    client.force_login(user)
    return client, user, dept


def _criar_pendente(tenant, dept, user, *, risco="high", acao="write", nome="Arquivo sensível"):
    machine = MachineInstance.objects.create(
        tenant=tenant, user=user, instance_key=f"pc-{nome}", name=f"PC {nome}"
    )
    scope = ResourceScope.objects.create(
        tenant=tenant,
        name=nome,
        scope_type="local",
        resource_id=f"local-{nome}",
        path=f"/srv/{nome}",
        allowed_departments=[dept.name],
        allowed_actions=[acao],
        allow_read=True,
        allow_write=True,
    )
    return ExecutionRequest.objects.create(
        tenant=tenant,
        user=user,
        department=dept,
        machine=machine,
        resource_scope=scope,
        action=acao,
        payload={"arquivo": "dados.xlsx"},
        status="pending_policy",
        risk_level=risco,
        approval_required=True,
    )


class TestInboxEstadosEAcao:
    def test_estado_vazio_acionavel(self, admin_client):
        client, _, _ = admin_client
        resp = client.get(reverse("interface_no_code:inbox_aprovacao"))
        assert resp.status_code == 200
        html = resp.content.decode()
        assert "Nenhuma aprovação pendente" in html or "nada pendente" in html.lower()
        assert "Início" in html or reverse("interface_no_code:home") in html

    def test_lista_exibe_contexto_e_acoes(self, admin_client, tenant):
        client, user, dept = admin_client
        pedido = _criar_pendente(tenant, dept, user, risco="critical")
        resp = client.get(reverse("interface_no_code:inbox_aprovacao"))
        assert resp.status_code == 200
        html = resp.content.decode()
        assert "Arquivo sensível" in html or pedido.action in html
        assert 'name="novo_payload"' in html
        assert "Editar payload" in html or "Editar" in html
        assert reverse("interface_no_code:decidir_aprovacao", args=[pedido.id, "aprovar"]) in html
        assert reverse("interface_no_code:decidir_aprovacao", args=[pedido.id, "rejeitar"]) in html
        assert reverse("interface_no_code:decidir_aprovacao", args=[pedido.id, "editar"]) in html
        assert "critical" in html.lower() or "crítico" in html.lower() or "alto" in html.lower()

    def test_decisao_aprovar_funciona(self, admin_client, tenant):
        client, user, dept = admin_client
        pedido = _criar_pendente(tenant, dept, user, risco="low")
        resp = client.post(
            reverse("interface_no_code:decidir_aprovacao", args=[pedido.id, "aprovar"]),
            follow=False,
        )
        assert resp.status_code == 302
        assert resp.url == reverse("interface_no_code:inbox_aprovacao")
        pedido.refresh_from_db()
        assert pedido.status != "pending_policy"
