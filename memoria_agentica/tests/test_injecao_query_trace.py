# TRACE: 008-alta-coesao-baixo-acoplamento | Testes TDD para query real e rastreabilidade da injeção de memória. | sha256:2b0b5fa0
"""Testes TDD para query real e rastreabilidade da injeção de memória."""

from __future__ import annotations

from unittest.mock import patch

from django.test import TestCase

from memoria_agentica.services.fachada import MemoriaService


class TestInjecaoQueryTrace(TestCase):
    """Contrato de query e trace na injeção."""

    @patch("memoria_agentica.services.fachada.EpochAdapter")
    @patch.object(MemoriaService, "_verificar_politica_ia", return_value=True)
    def test_injecao_usa_query_do_contexto(self, _mock_politica, mock_adapter):
        mock_adapter.return_value.search.return_value = []
        mock_adapter.return_value.get_hot_summary_snapshot.return_value = ""
        servico = MemoriaService(
            contexto={
                "tenant_id": "t1",
                "agente_id": "a1",
                "usuario_id": "u1",
                "sessao_id": "s1",
                "query": "como gerar relatório mensal",
            }
        )
        servico.injetar_contexto()
        self.assertTrue(servico.adapter.search.called)
        for chamada in servico.adapter.search.call_args_list:
            self.assertEqual(chamada.kwargs["query"], "como gerar relatório mensal")

    @patch("memoria_agentica.services.fachada.EpochAdapter")
    @patch.object(MemoriaService, "_verificar_politica_ia", return_value=True)
    def test_trace_injecao_registra_metricas(self, _mock_politica, mock_adapter):
        mock_adapter.return_value.search.return_value = []
        mock_adapter.return_value.get_hot_summary_snapshot.return_value = ""
        servico = MemoriaService(
            contexto={"tenant_id": "t1", "agente_id": "a1", "sessao_id": "s1", "query": "x"}
        )
        servico.injetar_contexto()
        trace = servico.ultimo_trace_injecao
        self.assertFalse(trace.get("bloqueada_por_politica"))
        self.assertIn("qtd_recuperada", trace)
        self.assertIn("qtd_injetada", trace)
        self.assertIn("camadas_consultadas", trace)

    @patch("memoria_agentica.services.fachada.EpochAdapter")
    @patch.object(MemoriaService, "_verificar_politica_ia", return_value=False)
    def test_trace_bloqueio_politica(self, _mock_politica, mock_adapter):
        mock_adapter.return_value.search.return_value = []
        mock_adapter.return_value.get_hot_summary_snapshot.return_value = ""
        servico = MemoriaService(contexto={"tenant_id": "t1", "sessao_id": "s1"})
        resultado = servico.injetar_contexto()
        self.assertEqual(resultado, "")
        self.assertTrue(servico.ultimo_trace_injecao.get("bloqueada_por_politica"))
