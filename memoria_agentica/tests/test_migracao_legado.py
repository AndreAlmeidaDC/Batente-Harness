# TRACE: 008-alta-coesao-baixo-acoplamento | Testes TDD para migração idempotente de EpisodicMemory para CoALA. | sha256:8b7ceed6
"""Testes TDD para migração idempotente de EpisodicMemory para CoALA."""

from __future__ import annotations

from django.contrib.auth.models import User
from django.test import TestCase

from memoria.models import EpisodicMemory
from memoria_agentica.models import MemoriaNota
from memoria_agentica.services.migracao_legado import MigracaoMemoriaLegadaService
from multi_tenant.models import Department, Employee, Tenant


class TestMigracaoMemoriaLegada(TestCase):
    """Migração idempotente do legado para MemoriaNota."""

    def setUp(self):
        self.tenant = Tenant.objects.create(name="T", active_plan_status="ACTIVE")
        self.dept = Department.objects.create(tenant=self.tenant, name="D")
        self.user = User.objects.create_user(username="u_mig", password="x")
        self.emp = Employee.objects.create(user=self.user, department=self.dept)
        EpisodicMemory.objects.create(employee=self.emp, key="preferencia", value={"fmt": "csv"})

    def test_migracao_cria_nota_canonica(self):
        svc = MigracaoMemoriaLegadaService()
        res = svc.migrar_employee(employee_id=str(self.emp.id))
        self.assertEqual(res["criadas"], 1)
        nota = MemoriaNota.objects.get(tenant=self.tenant, usuario=self.user)
        self.assertEqual(nota.fonte, "migracao_legado")
        self.assertIn("preferencia", nota.conteudo)

    def test_migracao_idempotente(self):
        svc = MigracaoMemoriaLegadaService()
        svc.migrar_employee(employee_id=str(self.emp.id))
        res2 = svc.migrar_employee(employee_id=str(self.emp.id))
        self.assertEqual(res2["criadas"], 0)
        self.assertEqual(
            MemoriaNota.objects.filter(tenant=self.tenant, usuario=self.user).count(), 1
        )
