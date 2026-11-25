# TRACE: 008-alta-coesao-baixo-acoplamento | Testes TDD para enforcement da configuração efetiva de memória. | sha256:bba4e08f
"""Testes TDD para enforcement da configuração efetiva de memória.

Define o contrato de precedência e aplicação de camadas/limites antes da
implementação (TDD imutável).
"""

from __future__ import annotations

from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase

from agente_runtime.models import AgentTemplate
from memoria_agentica.models import ConfiguracaoMemoria
from memoria_agentica.services.fachada import MemoriaService
from multi_tenant.models import Department, Tenant


class TestConfiguracaoEfetivaMemoria(TestCase):
    """Precedência e enforcement de ConfiguracaoMemoria."""

    def setUp(self):
        self.tenant = Tenant.objects.create(name="T", active_plan_status="ACTIVE")
        self.dept = Department.objects.create(tenant=self.tenant, name="D")
        self.agente = AgentTemplate.objects.create(department=self.dept, name="A")
        self.user = User.objects.create_user(username="u_cfg", password="x")
        self.contexto = {
            "tenant_id": str(self.tenant.id),
            "department_id": str(self.dept.id),
            "agente_id": str(self.agente.id),
            "usuario_id": str(self.user.id),
            "sessao_id": "sessao-1",
            "query": "como fazer relatório",
        }

    def _servico(self, mock_adapter_cls):
        mock_adapter_cls.return_value.search.return_value = []
        mock_adapter_cls.return_value.get_hot_summary_snapshot.return_value = ""
        return MemoriaService(contexto=self.contexto)

    @patch("memoria_agentica.services.fachada.EpochAdapter")
    @patch.object(MemoriaService, "_verificar_politica_ia", return_value=True)
    def test_sem_configuracao_usa_defaults_seguros(self, _mock_politica, mock_adapter):
        """Sem ConfiguracaoMemoria explícita, usa defaults seguros e não quebra."""
        servico = self._servico(mock_adapter)
        cfg = servico.obter_configuracao_efetiva()
        self.assertTrue(cfg.working_habilitado)
        self.assertTrue(cfg.semantic_habilitado)
        self.assertEqual(cfg.min_confianca, 0.3)
        self.assertEqual(cfg.max_itens_injecao, 10)

    @patch("memoria_agentica.services.fachada.EpochAdapter")
    @patch.object(MemoriaService, "_verificar_politica_ia", return_value=True)
    def test_precedencia_usuario_sobre_agente(self, _mock_politica, mock_adapter):
        """Configuração de usuário tem precedência sobre agente."""
        ConfiguracaoMemoria.objects.create(
            agente=self.agente,
            semantic_habilitado=True,
            episodic_habilitado=True,
            procedural_habilitado=True,
            working_habilitado=True,
        )
        ConfiguracaoMemoria.objects.create(
            usuario=self.user,
            semantic_habilitado=False,
            episodic_habilitado=True,
            procedural_habilitado=True,
            working_habilitado=True,
        )
        cfg = self._servico(mock_adapter).obter_configuracao_efetiva()
        self.assertFalse(cfg.semantic_habilitado)
        self.assertEqual(cfg.escopo_origem, "usuario")

    @patch("memoria_agentica.services.fachada.EpochAdapter")
    @patch.object(MemoriaService, "_verificar_politica_ia", return_value=True)
    def test_camada_desabilitada_nao_e_consultada(self, _mock_politica, mock_adapter):
        """Camada desabilitada na config efetiva não deve ser buscada."""
        ConfiguracaoMemoria.objects.create(
            tenant=self.tenant,
            semantic_habilitado=False,
            episodic_habilitado=True,
            procedural_habilitado=True,
            working_habilitado=True,
        )
        servico = self._servico(mock_adapter)
        servico.injetar_contexto()
        tipos = [c.kwargs.get("memory_type") for c in servico.adapter.search.call_args_list]
        self.assertNotIn("semantic_note", tipos)
        self.assertIn("episode", tipos)

    @patch("memoria_agentica.services.fachada.EpochAdapter")
    @patch.object(MemoriaService, "_verificar_politica_ia", return_value=True)
    def test_armazenar_nota_respeita_camada_desabilitada(self, _mock_politica, mock_adapter):
        """Não deve armazenar nota semântica quando camada está desabilitada."""
        ConfiguracaoMemoria.objects.create(
            tenant=self.tenant,
            semantic_habilitado=False,
            episodic_habilitado=True,
            procedural_habilitado=True,
            working_habilitado=True,
        )
        servico = self._servico(mock_adapter)
        servico.armazenar_nota(nota={"conteudo": "x"})
        servico.adapter.remember.assert_not_called()
