# TRACE: 008-alta-coesao-baixo-acoplamento | Testes TDD para descontinuação controlada da memória legada por tenant. | sha256:097b16a3
"""Testes TDD para descontinuação controlada da memória legada por tenant."""

from __future__ import annotations

from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase, override_settings

from memoria.models import EpisodicMemory
from memoria_agentica.models import ConfiguracaoMemoria
from memoria_agentica.services.fachada import MemoriaService
from multi_tenant.models import Department, Employee, Tenant


class TestDescontinuacaoLegadoPorTenant(TestCase):
    """Isolamento e controle por tenant da leitura legada."""

    def setUp(self):
        self.t1 = Tenant.objects.create(name="T1", active_plan_status="ACTIVE")
        self.t2 = Tenant.objects.create(name="T2", active_plan_status="ACTIVE")
        self.d1 = Department.objects.create(tenant=self.t1, name="D1")
        self.d2 = Department.objects.create(tenant=self.t2, name="D2")
        self.u1 = User.objects.create_user(username="u1l", password="x")
        self.u2 = User.objects.create_user(username="u2l", password="x")
        self.e1 = Employee.objects.create(user=self.u1, department=self.d1)
        self.e2 = Employee.objects.create(user=self.u2, department=self.d2)
        EpisodicMemory.objects.create(employee=self.e1, key="k1", value={"v": "segredo-t1"})
        EpisodicMemory.objects.create(employee=self.e2, key="k2", value={"v": "segredo-t2"})

    def _svc(self, tenant, dept, user, emp):
        return MemoriaService(
            contexto={
                "tenant_id": str(tenant.id),
                "department_id": str(dept.id),
                "usuario_id": str(user.id),
                "employee_id": str(emp.id),
                "sessao_id": "s1",
                "query": "k",
            }
        )

    @override_settings(MEMORIA_LEGADO_LEITURA_HABILITADA=True)
    @patch("memoria_agentica.services.fachada.EpochAdapter")
    @patch.object(MemoriaService, "_verificar_politica_ia", return_value=True)
    def test_tenant_desabilitado_nao_le_legado_mas_outro_tenant_le(self, _pol, mock_adapter):
        mock_adapter.return_value.search.return_value = []
        mock_adapter.return_value.get_hot_summary_snapshot.return_value = ""
        ConfiguracaoMemoria.objects.create(tenant=self.t1, legado_leitura_habilitado=False)

        texto_t1 = self._svc(self.t1, self.d1, self.u1, self.e1).injetar_contexto()
        texto_t2 = self._svc(self.t2, self.d2, self.u2, self.e2).injetar_contexto()

        self.assertNotIn("segredo-t1", texto_t1)
        self.assertIn("segredo-t2", texto_t2)

    @override_settings(MEMORIA_LEGADO_LEITURA_HABILITADA=False)
    @patch("memoria_agentica.services.fachada.EpochAdapter")
    @patch.object(MemoriaService, "_verificar_politica_ia", return_value=True)
    def test_flag_global_false_bloqueia_todos(self, _pol, mock_adapter):
        mock_adapter.return_value.search.return_value = []
        mock_adapter.return_value.get_hot_summary_snapshot.return_value = ""
        texto = self._svc(self.t1, self.d1, self.u1, self.e1).injetar_contexto()
        self.assertNotIn("segredo-t1", texto)
