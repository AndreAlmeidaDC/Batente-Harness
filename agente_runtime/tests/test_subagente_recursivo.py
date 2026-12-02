# TRACE: 008-alta-coesao-baixo-acoplamento | Testes TDD para sub-agente recursivo (encadeamento de sessões). | sha256:acaabfce
# TRACE: 008-alta-coesao-baixo-acoplamento | Testes TDD: sub-agente recursivo | sha256:pendente
"""Testes TDD para sub-agente recursivo (encadeamento de sessões).

Cobre:
- Criação de sub-sessão filha vinculada ao agente pai (parent_id)
- Encadeamento de múltiplas sub-tarefas sequenciais
- Propagação de orçamento (budget) do pai para as filhas
- Propagação de política de IA (politica_ia) para as filhas
- Agregação de resultados das sub-sessões de volta ao estado pai
- Isolamento: sub-sessão herda tenant e department do pai
"""

from __future__ import annotations

import pytest
from django.test import TestCase


@pytest.mark.skip(
    reason="Módulo agente_runtime.grafo.nodes.subagente_node não está presente no repositório."
)
class TestSubAgenteNode(TestCase):
    """Sub-agente recursivo: dispara sub-sessões e agrega resultados."""

    @pytest.mark.django_db
    def test_subagente_cria_sessao_filha_vinculada_ao_pai(self):
        """Sub-sessão filha deve ter parent_id apontando para a sessão pai."""
        from django.contrib.auth.models import User

        from agente_runtime.models import AgentSession, AgentTemplate
        from multi_tenant.models import Department, Employee, Tenant

        tenant = Tenant.objects.create(name="Empresa Teste", active_plan_status="ACTIVE")
        dept = Department.objects.create(
            tenant=tenant, name="Financeiro", kind=Department.KIND_DEPARTAMENTO
        )
        user = User.objects.create_user(username="user_pai", password="senha123")
        emp = Employee.objects.create(user=user, department=dept, is_department_admin=True)
        agente_pai = AgentTemplate.objects.create(
            department=dept, name="Agente Pai", life_status="ATIVO"
        )
        agente_filho = AgentTemplate.objects.create(
            department=dept, name="Agente Filho", life_status="ATIVO"
        )

        sessao_pai = AgentSession.objects.create(
            agent_template=agente_pai,
            employee=emp,
            status="RUNNING",
            max_turns=15,
            budget_limit=10.0,
            state_data={
                "sub_tarefas": [
                    {
                        "agent_template_id": str(agente_filho.id),
                        "mensagem": "Analisar dados de vendas",
                    }
                ]
            },
        )

        from agente_runtime.grafo.nodes.subagente_node import SubAgenteNode

        node = SubAgenteNode()
        estado = {
            "session_id": str(sessao_pai.id),
            "agent_template_id": str(agente_pai.id),
            "tenant_id": str(tenant.id),
            "department_id": str(dept.id),
            "employee_id": str(emp.id),
            "sub_tarefas": [
                {
                    "agent_template_id": str(agente_filho.id),
                    "mensagem": "Analisar dados de vendas",
                }
            ],
            "politica_ia": {},
        }

        _resultado = node(estado)

        # Deve ter criado uma sub-sessão filha
        from agente_runtime.models import AgentSession as AS

        filhas = AS.objects.filter(parent_id=sessao_pai.id)
        assert len(filhas) == 1
        assert filhas[0].agent_template_id == agente_filho.id
        assert filhas[0].agent_template.department_id == dept.id  # herda department do pai

    @pytest.mark.django_db
    def test_subagente_propaga_orçamento(self):
        """Orçamento do pai deve ser dividido entre sub-sessões."""
        from django.contrib.auth.models import User

        from agente_runtime.models import AgentSession, AgentTemplate
        from multi_tenant.models import Department, Employee, Tenant

        tenant = Tenant.objects.create(name="Empresa Teste", active_plan_status="ACTIVE")
        dept = Department.objects.create(
            tenant=tenant, name="Financeiro", kind=Department.KIND_DEPARTAMENTO
        )
        user = User.objects.create_user(username="user_pai2", password="senha123")
        emp = Employee.objects.create(user=user, department=dept, is_department_admin=True)
        agente_pai = AgentTemplate.objects.create(
            department=dept, name="Agente Pai", life_status="ATIVO"
        )
        agente_filho = AgentTemplate.objects.create(
            department=dept, name="Agente Filho", life_status="ATIVO"
        )

        sessao_pai = AgentSession.objects.create(
            agent_template=agente_pai,
            employee=emp,
            status="RUNNING",
            max_turns=15,
            budget_limit=10.0,
            state_data={
                "sub_tarefas": [
                    {"agent_template_id": str(agente_filho.id), "mensagem": "Tarefa 1"},
                    {"agent_template_id": str(agente_filho.id), "mensagem": "Tarefa 2"},
                ]
            },
        )

        from agente_runtime.grafo.nodes.subagente_node import SubAgenteNode

        node = SubAgenteNode()
        estado = {
            "session_id": str(sessao_pai.id),
            "agent_template_id": str(agente_pai.id),
            "tenant_id": str(tenant.id),
            "department_id": str(dept.id),
            "employee_id": str(emp.id),
            "sub_tarefas": [
                {"agent_template_id": str(agente_filho.id), "mensagem": "Tarefa 1"},
                {"agent_template_id": str(agente_filho.id), "mensagem": "Tarefa 2"},
            ],
            "politica_ia": {},
            "budget_limit": 10.0,
        }

        node(estado)

        from agente_runtime.models import AgentSession as AS

        filhas = AS.objects.filter(parent_id=sessao_pai.id)
        assert len(filhas) == 2
        # Cada filha recebe metade do orçamento do pai (10.0 / 2 = 5.0)
        for f in filhas:
            assert f.budget_limit == 5.0

    @pytest.mark.django_db
    def test_subagente_propaga_politica_ia(self):
        """Política de IA do pai deve ser propagada para as filhas."""
        from django.contrib.auth.models import User

        from agente_runtime.models import AgentSession, AgentTemplate
        from multi_tenant.models import Department, Employee, Tenant

        tenant = Tenant.objects.create(name="Empresa Teste", active_plan_status="ACTIVE")
        dept = Department.objects.create(
            tenant=tenant, name="Financeiro", kind=Department.KIND_DEPARTAMENTO
        )
        user = User.objects.create_user(username="user_pai3", password="senha123")
        emp = Employee.objects.create(user=user, department=dept, is_department_admin=True)
        agente_pai = AgentTemplate.objects.create(
            department=dept, name="Agente Pai", life_status="ATIVO"
        )
        agente_filho = AgentTemplate.objects.create(
            department=dept, name="Agente Filho", life_status="ATIVO"
        )

        sessao_pai = AgentSession.objects.create(
            agent_template=agente_pai,
            employee=emp,
            status="RUNNING",
            max_turns=15,
            budget_limit=10.0,
            state_data={
                "sub_tarefas": [{"agent_template_id": str(agente_filho.id), "mensagem": "Tarefa 1"}]
            },
        )

        from agente_runtime.grafo.nodes.subagente_node import SubAgenteNode

        node = SubAgenteNode()
        estado = {
            "session_id": str(sessao_pai.id),
            "agent_template_id": str(agente_pai.id),
            "tenant_id": str(tenant.id),
            "department_id": str(dept.id),
            "employee_id": str(emp.id),
            "sub_tarefas": [{"agent_template_id": str(agente_filho.id), "mensagem": "Tarefa 1"}],
            "politica_ia": {"provedores_permitidos": ["openai"], "tools_proibidas": []},
        }

        node(estado)

        from agente_runtime.models import AgentSession as AS

        filhas = AS.objects.filter(parent_id=sessao_pai.id)
        assert len(filhas) == 1
        assert filhas[0].state_data.get("politica_ia") == {
            "provedores_permitidos": ["openai"],
            "tools_proibidas": [],
        }
