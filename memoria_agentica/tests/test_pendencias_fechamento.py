# TRACE: 008-alta-coesao-baixo-acoplamento | Testes TDD para fechamento de pendências P1/P2 de memória agêntica. | sha256:dda81434
"""Testes TDD para fechamento de pendências P1/P2 de memória agêntica."""

from __future__ import annotations

from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase

from memoria.models import EpisodicMemory
from memoria_agentica.models import MemoriaGovernancaEvento, MemoriaNota
from memoria_agentica.services.governanca import ServicoGovernancaMemoria
from memoria_agentica.services.migracao_legado import MigracaoMemoriaLegadaService
from multi_tenant.models import Department, Employee, Tenant


class TestReciboGovernancaPersistido(TestCase):
    """C2: recibo persistido de governança."""

    def setUp(self):
        self.tenant = Tenant.objects.create(name="Tg", active_plan_status="ACTIVE")
        self.dept = Department.objects.create(tenant=self.tenant, name="Dg")
        self.user = User.objects.create_user(username="ug", password="x")
        MemoriaNota.objects.create(
            tenant=self.tenant,
            usuario=self.user,
            tipo="fato",
            conteudo="x",
            confianca=0.8,
            fonte="manual",
            epochdb_id="ep-g1",
        )

    def test_purge_gera_recibo_persistido(self):
        svc = ServicoGovernancaMemoria(adapter=type("A", (), {"esquecer": lambda *a, **k: None})())
        svc.purgar_por_usuario(tenant_id=str(self.tenant.id), usuario_id=str(self.user.id))
        evento = MemoriaGovernancaEvento.objects.get(tenant=self.tenant)
        self.assertEqual(evento.acao, "purgar_por_usuario")
        self.assertEqual(evento.django_removidos, 1)


class TestQuarentenaCuradoria(TestCase):
    """Curadoria de quarentena no espelho Django."""

    def setUp(self):
        self.tenant = Tenant.objects.create(name="Tq", active_plan_status="ACTIVE")
        self.nota = MemoriaNota.objects.create(
            tenant=self.tenant,
            tipo="fato",
            conteudo="suspeita",
            confianca=0.1,
            fonte="manual",
            quarentenada=True,
        )

    def test_nota_quarentenada_flag(self):
        self.assertTrue(MemoriaNota.objects.get(pk=self.nota.pk).quarentenada)


class TestMigracaoMassaRelatorio(TestCase):
    """B1: migração em massa com relatório por tenant."""

    def setUp(self):
        self.t1 = Tenant.objects.create(name="T1m", active_plan_status="ACTIVE")
        self.t2 = Tenant.objects.create(name="T2m", active_plan_status="ACTIVE")
        self.d1 = Department.objects.create(tenant=self.t1, name="D1m")
        self.d2 = Department.objects.create(tenant=self.t2, name="D2m")
        self.u1 = User.objects.create_user(username="u1m", password="x")
        self.u2 = User.objects.create_user(username="u2m", password="x")
        self.e1 = Employee.objects.create(user=self.u1, department=self.d1)
        self.e2 = Employee.objects.create(user=self.u2, department=self.d2)
        EpisodicMemory.objects.create(employee=self.e1, key="k1", value={"v": 1})
        EpisodicMemory.objects.create(employee=self.e2, key="k2", value={"v": 2})

    def test_migrar_todos_retorna_relatorio_por_tenant(self):
        svc = MigracaoMemoriaLegadaService()
        rel = svc.migrar_todos()
        self.assertIn("tenants", rel)
        self.assertGreaterEqual(rel["total_criadas"], 2)
        self.assertIn(str(self.t1.id), rel["tenants"])
