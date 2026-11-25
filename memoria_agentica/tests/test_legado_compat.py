# TRACE: 008-alta-coesao-baixo-acoplamento | Testes TDD para compatibilidade de leitura com memória episódica legada. | sha256:06064792
"""Testes TDD para compatibilidade de leitura com memória episódica legada."""

from __future__ import annotations

from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase

from memoria.models import EpisodicMemory
from memoria_agentica.services.fachada import MemoriaService
from multi_tenant.models import Department, Employee, Tenant


class TestLegadoEpisodicoCompat(TestCase):
    """Compatibilidade de leitura da memória episódica legada."""

    def setUp(self):
        self.tenant = Tenant.objects.create(name="T", active_plan_status="ACTIVE")
        self.dept = Department.objects.create(tenant=self.tenant, name="D")
        self.user = User.objects.create_user(username="u_leg", password="x")
        self.emp = Employee.objects.create(user=self.user, department=self.dept)
        EpisodicMemory.objects.create(
            employee=self.emp, key="preferencia", value={"formato": "csv"}
        )

    @patch("memoria_agentica.services.fachada.EpochAdapter")
    @patch.object(MemoriaService, "_verificar_politica_ia", return_value=True)
    def test_injecao_inclui_legado_com_proveniencia(self, _pol, mock_adapter):
        mock_adapter.return_value.search.return_value = []
        mock_adapter.return_value.get_hot_summary_snapshot.return_value = ""
        servico = MemoriaService(
            contexto={
                "tenant_id": str(self.tenant.id),
                "department_id": str(self.dept.id),
                "usuario_id": str(self.user.id),
                "employee_id": str(self.emp.id),
                "sessao_id": "s1",
                "query": "relatorio",
            }
        )
        texto = servico.injetar_contexto()
        self.assertIn("preferencia", texto.lower())
        self.assertTrue(servico.ultimo_trace_injecao.get("legado_itens", 0) >= 1)
