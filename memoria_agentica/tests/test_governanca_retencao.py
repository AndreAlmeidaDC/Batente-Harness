# TRACE: 008-alta-coesao-baixo-acoplamento | Testes TDD P2 para governança, retenção e DSAR da memória agêntica. | sha256:55eb1672
"""Testes TDD P2 para governança, retenção e DSAR da memória agêntica."""

from __future__ import annotations

from django.contrib.auth.models import User
from django.test import TestCase

from memoria_agentica.models import MemoriaNota
from memoria_agentica.services.governanca import ServicoGovernancaMemoria
from multi_tenant.models import Department, Tenant


class TestGovernancaRetencaoMemoria(TestCase):
    """Governança e retenção de memória por escopo."""

    def setUp(self):
        self.t1 = Tenant.objects.create(name="T1", active_plan_status="ACTIVE")
        self.t2 = Tenant.objects.create(name="T2", active_plan_status="ACTIVE")
        self.d1 = Department.objects.create(tenant=self.t1, name="D1")
        self.u1 = User.objects.create_user(username="u1g", password="x")
        self.u2 = User.objects.create_user(username="u2g", password="x")
        MemoriaNota.objects.create(
            tenant=self.t1,
            department=self.d1,
            usuario=self.u1,
            tipo="fato",
            conteudo="a",
            confianca=0.8,
            fonte="manual",
        )
        MemoriaNota.objects.create(
            tenant=self.t1,
            department=self.d1,
            usuario=self.u2,
            tipo="fato",
            conteudo="b",
            confianca=0.8,
            fonte="manual",
        )
        MemoriaNota.objects.create(
            tenant=self.t2, tipo="fato", conteudo="c", confianca=0.8, fonte="manual"
        )

    def test_listar_dsar_filtra_por_tenant_e_usuario(self):
        svc = ServicoGovernancaMemoria()
        itens = svc.listar_para_dsar(tenant_id=str(self.t1.id), usuario_id=str(self.u1.id))
        self.assertEqual(len(itens), 1)
        self.assertEqual(itens[0].conteudo, "a")

    def test_purgar_por_usuario_remove_apenas_escopo(self):
        svc = ServicoGovernancaMemoria()
        removidos = svc.purgar_por_usuario(tenant_id=str(self.t1.id), usuario_id=str(self.u1.id))
        self.assertEqual(removidos, 1)
        self.assertTrue(MemoriaNota.objects.filter(tenant=self.t1, usuario=self.u2).exists())
        self.assertTrue(MemoriaNota.objects.filter(tenant=self.t2).exists())

    def test_expirar_notas_marca_expirada(self):
        svc = ServicoGovernancaMemoria()
        qtd = svc.expirar_notas(tenant_id=str(self.t1.id))
        self.assertEqual(qtd, 2)
        self.assertEqual(MemoriaNota.objects.filter(tenant=self.t1, expirada=True).count(), 2)


class TestGovernancaPurgeEpochDB(TestCase):
    """Integração de purge com EpochDB (C2)."""

    def setUp(self):
        self.t1 = Tenant.objects.create(name="T1e", active_plan_status="ACTIVE")
        self.d1 = Department.objects.create(tenant=self.t1, name="D1e")
        self.u1 = User.objects.create_user(username="u1e", password="x")
        self.nota = MemoriaNota.objects.create(
            tenant=self.t1,
            department=self.d1,
            usuario=self.u1,
            tipo="fato",
            conteudo="segredo",
            confianca=0.8,
            fonte="manual",
            epochdb_id="ep-123",
        )

    def test_purgar_por_usuario_chama_adapter(self):
        chamadas = []

        class FakeAdapter:
            def esquecer(self, memory_id, *, hard=False):
                chamadas.append((memory_id, hard))

        svc = ServicoGovernancaMemoria(adapter=FakeAdapter())
        removidos = svc.purgar_por_usuario(tenant_id=str(self.t1.id), usuario_id=str(self.u1.id))
        self.assertEqual(removidos, 1)
        self.assertEqual(chamadas, [("ep-123", False)])
        self.assertEqual(svc.ultima_evidencia.get("epochdb_removidos"), 1)
        self.assertEqual(svc.ultima_evidencia.get("django_removidos"), 1)


class TestGovernancaSessao(TestCase):
    """Purge por sessão (C2)."""

    def setUp(self):
        from agente_runtime.models import AgentSession, AgentTemplate
        from multi_tenant.models import Employee

        self.t1 = Tenant.objects.create(name="Ts", active_plan_status="ACTIVE")
        self.d1 = Department.objects.create(tenant=self.t1, name="Ds")
        self.u1 = User.objects.create_user(username="us1", password="x")
        self.emp = Employee.objects.create(user=self.u1, department=self.d1)
        self.template = AgentTemplate.objects.create(department=self.d1, name="A")
        self.sessao = AgentSession.objects.create(
            agent_template=self.template, employee=self.emp, status="COMPLETED"
        )
        self.nota = MemoriaNota.objects.create(
            tenant=self.t1,
            usuario=self.u1,
            tipo="fato",
            conteudo="da sessao",
            confianca=0.8,
            fonte="manual",
            sessao_origem=self.sessao,
            epochdb_id="ep-s1",
        )
        MemoriaNota.objects.create(
            tenant=self.t1,
            usuario=self.u1,
            tipo="fato",
            conteudo="outra",
            confianca=0.8,
            fonte="manual",
        )

    def test_purgar_por_sessao_remove_apenas_sessao(self):
        chamadas = []

        class FakeAdapter:
            def esquecer(self, memory_id, *, hard=False):
                chamadas.append(memory_id)

        svc = ServicoGovernancaMemoria(adapter=FakeAdapter())
        removidos = svc.purgar_por_sessao(tenant_id=str(self.t1.id), sessao_id=str(self.sessao.id))
        self.assertEqual(removidos, 1)
        self.assertEqual(chamadas, ["ep-s1"])
        self.assertEqual(MemoriaNota.objects.filter(tenant=self.t1).count(), 1)
