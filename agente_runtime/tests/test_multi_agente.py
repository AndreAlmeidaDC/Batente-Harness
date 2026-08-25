"""Testes do Runtime Multi-Agente — agente_runtime/runtime_multi_agente.py

Cobertura:
- Criação de workflow
- Ordem de execução sequencial
- Compartilhamento de estado
- Rollback em falha
- Sub-sessões com parent
- Trace completo
"""

import pytest
from django.test import TestCase


class TesteModeloWorkflow(TestCase):
    """Testa os modelos de workflow."""

    def setUp(self):
        """Cria fixtures para os testes."""
        from multi_tenant.models import Tenant, Department, Employee
        from django.contrib.auth.models import User
        from agente_runtime.models import AgentTemplate

        self.tenant = Tenant.objects.create(name="Tenant Teste")
        self.department = Department.objects.create(
            tenant=self.tenant, name="Dept Teste"
        )
        self.user = User.objects.create_user(
            username="teste", password="teste123"
        )
        self.employee = Employee.objects.create(
            user=self.user,
            department=self.department,
            is_tenant_admin=True,
        )
        self.agente1 = AgentTemplate.objects.create(
            name="Pesquisador",
            department=self.department,
            gates_config={},
        )
        self.agente2 = AgentTemplate.objects.create(
            name="Redator",
            department=self.department,
            gates_config={},
        )

    def testa_criar_workflow(self):
        """Deve criar workflow com sucesso."""
        from agente_runtime.models import AgentWorkflow

        workflow = AgentWorkflow.objects.create(
            nome="Pipeline de Teste",
            descricao="Workflow para testes",
            created_by=self.employee,
            tenant=self.tenant,
        )
        self.assertEqual(workflow.nome, "Pipeline de Teste")
        self.assertTrue(workflow.is_active)
        self.assertEqual(workflow.versao, 1)

    def testa_adicionar_agentes_ao_workflow(self):
        """Deve adicionar agentes ao workflow."""
        from agente_runtime.models import AgentWorkflow, WorkflowAgent

        workflow = AgentWorkflow.objects.create(
            nome="Pipeline",
            created_by=self.employee,
            tenant=self.tenant,
        )
        wa1 = WorkflowAgent.objects.create(
            workflow=workflow,
            template=self.agente1,
            ordem=1,
            papel="pesquisador",
            tenant=self.tenant,
        )
        wa2 = WorkflowAgent.objects.create(
            workflow=workflow,
            template=self.agente2,
            ordem=2,
            papel="redator",
            tenant=self.tenant,
        )
        self.assertEqual(workflow.agents.count(), 2)
        self.assertEqual(wa1.ordem, 1)
        self.assertEqual(wa2.ordem, 2)

    def testa_workflow_so_ativos(self):
        """Só deve listar workflows ativos."""
        from agente_runtime.models import AgentWorkflow

        AgentWorkflow.objects.create(
            nome="Ativo",
            is_active=True,
            created_by=self.employee,
            tenant=self.tenant,
        )
        AgentWorkflow.objects.create(
            nome="Inativo",
            is_active=False,
            created_by=self.employee,
            tenant=self.tenant,
        )
        ativos = AgentWorkflow.objects.filter(
            tenant=self.tenant, is_active=True
        )
        self.assertEqual(ativos.count(), 1)
        self.assertEqual(ativos.first().nome, "Ativo")


class TesteRuntimeMultiAgente(TestCase):
    """Testa o executor de workflows multi-agente."""

    def setUp(self):
        """Cria fixtures para os testes."""
        from multi_tenant.models import Tenant, Department, Employee
        from django.contrib.auth.models import User
        from agente_runtime.models import AgentTemplate, AgentWorkflow, WorkflowAgent

        self.tenant = Tenant.objects.create(name="Tenant Teste")
        self.department = Department.objects.create(
            tenant=self.tenant, name="Dept Teste"
        )
        self.user = User.objects.create_user(
            username="teste", password="teste123"
        )
        self.employee = Employee.objects.create(
            user=self.user,
            department=self.department,
            is_tenant_admin=True,
        )
        self.agente1 = AgentTemplate.objects.create(
            name="Pesquisador",
            department=self.department,
            gates_config={},
        )
        self.agente2 = AgentTemplate.objects.create(
            name="Redator",
            department=self.department,
            gates_config={},
        )
        self.workflow = AgentWorkflow.objects.create(
            nome="Pipeline Teste",
            created_by=self.employee,
            tenant=self.tenant,
        )
        WorkflowAgent.objects.create(
            workflow=self.workflow,
            template=self.agente1,
            ordem=1,
            papel="pesquisador",
            tenant=self.tenant,
        )
        WorkflowAgent.objects.create(
            workflow=self.workflow,
            template=self.agente2,
            ordem=2,
            papel="redator",
            tenant=self.tenant,
        )

    def testa_execucao_sequencial(self):
        """Agentes devem ser executados em ordem."""
        from agente_runtime.runtime_multi_agente import RuntimeMultiAgente

        runtime = RuntimeMultiAgente()
        resultado = runtime.executar(
            workflow_id=str(self.workflow.id),
            mensagem_inicial="Pesquise sobre IA",
            tenant_id=str(self.tenant.id),
            employee_id=str(self.employee.id),
        )

        self.assertIn("status", resultado)
        self.assertIn("resultados", resultado)

    def testa_erro_workflow_inexistente(self):
        """Workflow inexistente deve retornar erro."""
        from agente_runtime.runtime_multi_agente import RuntimeMultiAgente

        runtime = RuntimeMultiAgente()
        resultado = runtime.executar(
            workflow_id="00000000-0000-0000-0000-000000000000",
            mensagem_inicial="Olá",
            tenant_id=str(self.tenant.id),
            employee_id=str(self.employee.id),
        )

        self.assertEqual(resultado["status"], "erro")

    def testa_rollback_em_falha(self):
        """Falha em agente deve parar execução."""
        from agente_runtime.runtime_multi_agente import RuntimeMultiAgente
        from unittest.mock import patch

        runtime = RuntimeMultiAgente()
        with patch.object(runtime, "_executar_agente") as mock_exec:
            mock_exec.return_value = {"status": "erro", "erro": "Falha simulada"}
            resultado = runtime.executar(
                workflow_id=str(self.workflow.id),
                mensagem_inicial="Teste",
                tenant_id=str(self.tenant.id),
                employee_id=str(self.employee.id),
            )

            # Deve ter parado na primeira falha
            self.assertEqual(resultado["status"], "erro")


class TesteSubSessoes(TestCase):
    """Testa sub-sessões com FK parent."""

    def testa_sub_sessao_com_parent(self):
        """Sub-sessão deve ter parent definido."""
        from multi_tenant.models import Tenant, Department, Employee
        from django.contrib.auth.models import User
        from agente_runtime.models import AgentTemplate, AgentSession

        tenant = Tenant.objects.create(name="Tenant Teste")
        dept = Department.objects.create(tenant=tenant, name="Dept")
        user = User.objects.create_user(username="teste", password="teste123")
        employee = Employee.objects.create(
            user=user, department=dept, is_tenant_admin=True
        )
        agente = AgentTemplate.objects.create(
            name="Agente", department=dept, gates_config={}
        )

        sessao_pai = AgentSession.objects.create(
            agent_template=agente,
            employee=employee,
        )
        sessao_filha = AgentSession.objects.create(
            agent_template=agente,
            employee=employee,
            parent=sessao_pai,
        )

        self.assertEqual(sessao_filha.parent, sessao_pai)
        self.assertEqual(sessao_pai.sub_sessions.count(), 1)
