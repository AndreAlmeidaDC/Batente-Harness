# TRACE: 008-alta-coesao-baixo-acoplamento | Testes de gate fail-closed: sem política de IA, memória bloqueada. | sha256:943efd92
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
            with patch.object(MemoriaService, "adapter") as mock_adapter:
                mock_adapter.search.return_value = []
                mock_adapter.get_hot_summary_snapshot.return_value = ""
                servico = MemoriaService(
                    contexto={"tenant_id": "tenant_x", "sessao_id": "sessao_y"}
                )
                resultado = servico.injetar_contexto()
                # Não deve retornar vazio apenas por falta de política
                self.assertIsInstance(resultado, str)
