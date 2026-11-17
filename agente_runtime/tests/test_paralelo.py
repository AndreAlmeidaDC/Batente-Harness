# TRACE: 008-alta-coesao-baixo-acoplamento | Testes para os nós de execução paralela de agentes. | sha256:e860a4dc
# TRACE: 008-alta-coesao-baixo-acoplamento | Testes de paralelismo (ParallelNode, JoinNode, DecidirParaleloNode) | sha256:placeholder
"""Testes para os nós de execução paralela de agentes."""

from unittest.mock import MagicMock, patch

from django.test import TestCase, override_settings

from agente_runtime.grafo.nodes.parallel_node import ParallelNode, JoinNode, LIMITE_PARALELO_PADRAO
from agente_runtime.grafo.nodes.decidir_paralelo import DecidirParaleloNode


class ParallelNodeTest(TestCase):
    def test_sem_atividades_paralelas_retorna_vazio(self):
        node = ParallelNode(tools=[], runtime_ref=lambda: None)
        estado = {"session_id": "sess-123", "live_status": {"phase": "idle", "steps": []}}
        resultado = node(estado)
        self.assertEqual(resultado, {})

    def test_limite_paralelo_padrao(self):
        self.assertEqual(LIMITE_PARALELO_PADRAO, 4)

    @patch("agente_runtime.models.AgentSession.objects.create")
    def test_dispara_sub_sessoes(self, mock_create):
        """Verifica que o ParallelNode cria sub-sessões e marca estado pendente."""
        mock_filha = MagicMock()
        mock_filha.id = "filha-abc"
        mock_create.return_value = mock_filha

        node = ParallelNode(tools=[], runtime_ref=lambda: None)
        estado = {
            "session_id": "sess-pai",
            "tenant_id": "tenant-1",
            "department_id": "depto-1",
            "employee_id": "emp-1",
            "agent_template_id": "tpl-1",
            "max_turns": 15,
            "budget_limit": 100.0,
            "politica_ia": {},
            "atividades_paralelas": [
                {"mensagem": "buscar cliente X"},
                {"mensagem": "gerar relatório Y"},
            ],
            "live_status": {"phase": "idle", "steps": []},
        }

        resultado = node(estado)

        self.assertEqual(mock_create.call_count, 2)
        self.assertEqual(resultado["sessoes_filhas_total"], 2)
        self.assertEqual(resultado["status"], "WAITING_PARALLEL")
        self.assertEqual(len(resultado["sessoes_filhas_ids"]), 2)


class JoinNodeTest(TestCase):
    def test_aguarda_quando_nem_todas_concluidas(self):
        node = JoinNode(tools=[], runtime_ref=lambda: None)
        estado = {
            "session_id": "sess-pai",
            "sessoes_filhas_ids": ["f1", "f2"],
            "sessoes_filhas_total": 2,
            "sessoes_filhas_concluidas": 1,
            "resultados_paralelos": [{"status": "COMPLETED"}],
            "live_status": {"phase": "idle", "steps": []},
        }
        resultado = node(estado)
        self.assertEqual(resultado["status"], "WAITING_PARALLEL")

    def test_agrega_resultados_quando_todas_concluidas(self):
        node = JoinNode(tools=[], runtime_ref=lambda: None)
        estado = {
            "session_id": "sess-pai",
            "sessoes_filhas_ids": ["f1", "f2"],
            "sessoes_filhas_total": 2,
            "sessoes_filhas_concluidas": 2,
            "resultados_paralelos": [
                {"status": "COMPLETED", "resultado": "resultado A", "custo": 1.0},
                {"status": "COMPLETED", "resultado": "resultado B", "custo": 2.0},
            ],
            "live_status": {"phase": "idle", "steps": []},
        }
        with patch("agente_runtime.models.AgentSession.objects.get") as mock_get:
            mock_sessao = MagicMock()
            mock_sessao.accumulated_cost = 0.0
            mock_get.return_value = mock_sessao
            resultado = node(estado)

        self.assertEqual(resultado["status"], "RUNNING")
        self.assertEqual(resultado["custo_paralelo_agregado"], 3.0)
        self.assertIn("resultado A", resultado["messages"][0].content)
        self.assertIn("resultado B", resultado["messages"][0].content)
        # Zera os campos de paralelismo após agregação
        self.assertEqual(resultado["sessoes_filhas_total"], 0)
        self.assertEqual(resultado["sessoes_filhas_concluidas"], 0)


class DecidirParaleloNodeTest(TestCase):
    def test_roteia_para_paralelo_quando_ha_atividades(self):
        node = DecidirParaleloNode(tools=[], runtime_ref=lambda: None)
        from langchain_core.messages import AIMessage

        estado = {
            "messages": [AIMessage(content="resposta", tool_calls=[])],
            "current_turn": 1,
            "max_turns": 15,
            "atividades_paralelas": [{"mensagem": "tarefa 1"}],
            "sessoes_filhas_ids": [],
            "modo_reflexivo": False,
        }
        rota = node(estado)
        self.assertEqual(rota, "paralelo")

    def test_roteia_para_join_quando_filhas_pendentes(self):
        node = DecidirParaleloNode(tools=[], runtime_ref=lambda: None)
        from langchain_core.messages import AIMessage

        estado = {
            "messages": [AIMessage(content="resposta", tool_calls=[])],
            "current_turn": 1,
            "max_turns": 15,
            "atividades_paralelas": [],
            "sessoes_filhas_ids": ["f1", "f2"],
            "sessoes_filhas_concluidas": 1,
            "sessoes_filhas_total": 2,
            "modo_reflexivo": False,
        }
        rota = node(estado)
        self.assertEqual(rota, "join")

    def test_roteia_para_reflexao_sem_paralelismo(self):
        node = DecidirParaleloNode(tools=[], runtime_ref=lambda: None)
        from langchain_core.messages import AIMessage

        estado = {
            "messages": [AIMessage(content="resposta final", tool_calls=[])],
            "current_turn": 1,
            "max_turns": 15,
            "atividades_paralelas": [],
            "sessoes_filhas_ids": [],
            "modo_reflexivo": True,
        }
        rota = node(estado)
        self.assertEqual(rota, "reflexao")
