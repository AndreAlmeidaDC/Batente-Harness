# TRACE: 008-alta-coesao-baixo-acoplamento | Testes de gate fail-closed: sem política de IA, memória bloqueada. | sha256:01eac74a
# TRACE: 008-alta-coesao-baixo-acoplamento | Testes de gate fail-closed de política de IA. | sha256:pendente
"""Testes de gate fail-closed: sem política de IA, memória bloqueada."""

from __future__ import annotations

from unittest.mock import patch

from django.test import TestCase


class TestGatePoliticaIAMemoria(TestCase):
    """Gate de política de IA para memória."""

    def test_sem_politica_ia_retorna_vazio(self):
        """Sem política de IA ativa, injetar_contexto retorna vazio."""
        from memoria_agentica.services.fachada import MemoriaService

        with patch.object(MemoriaService, "_verificar_politica_ia", return_value=False):
            servico = MemoriaService(contexto={"tenant_id": "tenant_x", "sessao_id": "sessao_y"})
            resultado = servico.injetar_contexto()
            self.assertEqual(resultado, "")

    def test_com_politica_ia_injeta_contexto(self):
        """Com política de IA ativa, injetar_contexto executa normalmente."""
        from memoria_agentica.services.fachada import MemoriaService

        with patch.object(MemoriaService, "_verificar_politica_ia", return_value=True):
            # `adapter` é atributo de instância (criado no __init__), então o
            # patch precisa ser da classe EpochAdapter, não do atributo.
            with patch("memoria_agentica.services.fachada.EpochAdapter") as mock_epoch:
                mock_adapter = mock_epoch.return_value
                mock_adapter.search.return_value = []
                mock_adapter.get_hot_summary_snapshot.return_value = ""
                servico = MemoriaService(
                    contexto={"tenant_id": "tenant_x", "sessao_id": "sessao_y"}
                )
                resultado = servico.injetar_contexto()
                # Não deve retornar vazio apenas por falta de política
                self.assertIsInstance(resultado, str)

    def test_gate_politica_cacheado_por_instancia(self):
        """O gate consulta a política uma vez por instância, não a cada camada."""
        from memoria_agentica.services.fachada import MemoriaService
        from multi_tenant.models import Tenant

        tenant = Tenant.objects.create(name="Gate Cache", active_plan_status="ACTIVE")
        servico = MemoriaService(contexto={"tenant_id": str(tenant.id), "sessao_id": "sessao_y"})

        with self.assertNumQueries(1):
            primeira = servico._verificar_politica_ia()
            segunda = servico._verificar_politica_ia()
        self.assertEqual(primeira, segunda)
