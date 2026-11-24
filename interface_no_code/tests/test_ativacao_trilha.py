# TRACE: 008-alta-coesao-baixo-acoplamento | Testes da trilha de ativação (S2/O2). | sha256:4632cda4
# TRACE: S2-ativacao | Testes da trilha de ativação da Empresa. | sha256:pending
"""Testes da trilha de ativação (S2/O2)."""

from __future__ import annotations

import pytest
from django.contrib.auth.models import User
from django.test import Client
from django.urls import reverse

from interface_no_code.models import AtivacaoTrilhaEtapa, PoliticaIA
from interface_no_code.services.ativacao import definir_status_etapa, obter_trilha, resumo_trilha
from multi_tenant.models import Department, Employee, Tenant


@pytest.fixture
def tenant(db):
    t = Tenant.objects.create(name="Empresa Trilha")
    PoliticaIA.objects.filter(tenant=t).delete()
    return t


@pytest.fixture
def dept(tenant):
    return Department.objects.create(name="Matriz", tenant=tenant)


@pytest.fixture
def admin_client(dept):
    user = User.objects.create_user(username="admin_trilha", password="senha-123")
    Employee.objects.create(user=user, department=dept, is_tenant_admin=True)
    client = Client()
    client.force_login(user)
    return client, user


class TestServicoTrilha:
    def test_etapa1_pendente_sem_politica(self, tenant):
        trilha = obter_trilha(tenant)
        assert trilha[0].numero == 1
        assert trilha[0].status == "em_andamento"
        assert all(e.status == "bloqueada" for e in trilha[1:])

    def test_etapa1_concluida_com_politica_ativa(self, tenant):
        PoliticaIA.objects.create(tenant=tenant, ativo=True, versao=1)
        trilha = obter_trilha(tenant)
        assert trilha[0].status == "concluida"

    def test_etapas_puladas_e_retomaveis(self, tenant):
        PoliticaIA.objects.create(tenant=tenant, ativo=True, versao=1)
        definir_status_etapa(tenant, 4, AtivacaoTrilhaEtapa.STATUS_PULADA)
        trilha = obter_trilha(tenant)
        e4 = next(e for e in trilha if e.numero == 4)
        assert e4.status == "pulada"

        definir_status_etapa(tenant, 4, AtivacaoTrilhaEtapa.STATUS_PENDENTE)
        trilha = obter_trilha(tenant)
        e4 = next(e for e in trilha if e.numero == 4)
        assert e4.status == "pendente"

    def test_resumo_conta_concluidas_e_puladas(self, tenant):
        PoliticaIA.objects.create(tenant=tenant, ativo=True, versao=1)
        definir_status_etapa(tenant, 3, AtivacaoTrilhaEtapa.STATUS_PULADA)
        resumo = resumo_trilha(tenant)
        assert resumo["concluidas"] >= 1  # politica
        assert resumo["puladas"] == 1


class TestTrilhaNoCanvas:
    def test_canvas_exibe_trilha_de_ativacao(self, admin_client, tenant):
        client, _ = admin_client
        resp = client.get(reverse("interface_no_code:politica_ia_detalhe"))
        assert resp.status_code == 200
        html = resp.content.decode()
        assert "Ativação da Empresa" in html or "Trilha de ativação" in html
        assert "Política de IA" in html
        assert "Conexão de IA" in html

    def test_pular_etapa_persiste_pendencia(self, admin_client, tenant):
        # política ativa para liberar ações de trilha além do gate (rota liberada)
        PoliticaIA.objects.create(tenant=tenant, ativo=True, versao=1)
        client, _ = admin_client
        url = reverse("interface_no_code:ativacao_trilha_acao", args=[4, "pular"])
        resp = client.post(url)
        assert resp.status_code in (302, 200)
        assert AtivacaoTrilhaEtapa.objects.filter(
            tenant=tenant, etapa=4, status=AtivacaoTrilhaEtapa.STATUS_PULADA
        ).exists()

    def test_retomar_etapa_pulada(self, admin_client, tenant):
        PoliticaIA.objects.create(tenant=tenant, ativo=True, versao=1)
        AtivacaoTrilhaEtapa.objects.create(
            tenant=tenant, etapa=2, status=AtivacaoTrilhaEtapa.STATUS_PULADA
        )
        client, _ = admin_client
        url = reverse("interface_no_code:ativacao_trilha_acao", args=[2, "retomar"])
        resp = client.post(url)
        assert resp.status_code in (302, 200)
        assert AtivacaoTrilhaEtapa.objects.filter(
            tenant=tenant, etapa=2, status=AtivacaoTrilhaEtapa.STATUS_PENDENTE
        ).exists()
