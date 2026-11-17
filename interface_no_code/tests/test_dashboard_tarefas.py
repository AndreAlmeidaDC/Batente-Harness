# TRACE: 008-alta-coesao-baixo-acoplamento | Testes TDD para o dashboard de tarefas dos agentes por departamento. | sha256:bda87bd0
# TRACE: 008-alta-coesao-baixo-acoplamento | Testes TDD: dashboard de tarefas por departamento | sha256:pendente
"""Testes TDD para o dashboard de tarefas dos agentes por departamento.

Cobre: listagem de agendamentos e execuções filtradas por departamento,
cores por status (verde/concluído, vermelho/erro, amarelo/executando,
cinza/pendente), e isolamento entre departamentos.
"""

from __future__ import annotations

from django.test import TestCase

import pytest


class TestDashboardTarefasPorDepartamento(TestCase):
    """Dashboard mostra apenas tarefas do departamento do usuário."""

    @pytest.mark.django_db
    def test_dashboard_filtra_por_departamento(self):
        from django.contrib.auth.models import User
        from django.test import Client
        from django.urls import reverse

        from agente_runtime.models import AgentTemplate, Agendamento, AgendamentoExecucao
        from multi_tenant.models import Department, Employee, Tenant

        tenant = Tenant.objects.create(name="Empresa Teste", active_plan_status="ACTIVE")
        dept_a = Department.objects.create(
            tenant=tenant, name="Financeiro", kind=Department.KIND_DEPARTAMENTO
        )
        dept_b = Department.objects.create(
            tenant=tenant, name="Juridico", kind=Department.KIND_DEPARTAMENTO
        )

        user_a = User.objects.create_user(username="user_a", password="senha123")
        Employee.objects.create(user=user_a, department=dept_a, is_department_admin=True)

        agente_a = AgentTemplate.objects.create(
            department=dept_a, name="Agente A", life_status="ATIVO"
        )
        agente_b = AgentTemplate.objects.create(
            department=dept_b, name="Agente B", life_status="ATIVO"
        )

        ag_a = Agendamento.objects.create(
            agent_template=agente_a,
            nome="Tarefa A",
            gatilho_tipo="CRON",
            dias_semana="1",
            hora=9,
            minuto=0,
            prompt="Tarefa A",
        )
        ag_b = Agendamento.objects.create(
            agent_template=agente_b,
            nome="Tarefa B",
            gatilho_tipo="CRON",
            dias_semana="1",
            hora=9,
            minuto=0,
            prompt="Tarefa B",
        )

        AgendamentoExecucao.objects.create(agendamento=ag_a, status="COMPLETED", resultado="ok")
        AgendamentoExecucao.objects.create(agendamento=ag_b, status="FAILED", resultado="erro")

        client = Client()
        assert client.login(username="user_a", password="senha123")

        resp = client.get(reverse("interface_no_code:dashboard_tarefas"))
        assert resp.status_code == 200
        conteudo = resp.content.decode()
        assert "Tarefa A" in conteudo
        assert "Tarefa B" not in conteudo  # isolamento: não vê do depto B


class TestCoresStatusDashboard(TestCase):
    """Blocos do dashboard usam cores corretas por status."""

    @pytest.mark.django_db
    def test_cores_por_status(self):
        from django.contrib.auth.models import User
        from django.test import Client
        from django.urls import reverse

        from agente_runtime.models import AgentTemplate, Agendamento, AgendamentoExecucao
        from multi_tenant.models import Department, Employee, Tenant

        tenant = Tenant.objects.create(name="Empresa Teste", active_plan_status="ACTIVE")
        dept = Department.objects.create(
            tenant=tenant, name="Financeiro", kind=Department.KIND_DEPARTAMENTO
        )
        user = User.objects.create_user(username="user", password="senha123")
        Employee.objects.create(user=user, department=dept, is_department_admin=True)

        agente = AgentTemplate.objects.create(department=dept, name="Agente", life_status="ATIVO")

        ag_completed = Agendamento.objects.create(
            agent_template=agente,
            nome="Concluída",
            gatilho_tipo="CRON",
            dias_semana="1",
            hora=9,
            minuto=0,
            prompt="X",
        )
        AgendamentoExecucao.objects.create(
            agendamento=ag_completed, status="COMPLETED", resultado="ok"
        )

        ag_failed = Agendamento.objects.create(
            agent_template=agente,
            nome="Falhou",
            gatilho_tipo="CRON",
            dias_semana="1",
            hora=10,
            minuto=0,
            prompt="X",
        )
        AgendamentoExecucao.objects.create(agendamento=ag_failed, status="FAILED", resultado="erro")

        ag_running = Agendamento.objects.create(
            agent_template=agente,
            nome="Executando",
            gatilho_tipo="CRON",
            dias_semana="1",
            hora=11,
            minuto=0,
            prompt="X",
        )
        AgendamentoExecucao.objects.create(
            agendamento=ag_running, status="RUNNING", resultado="executando"
        )

        ag_pending = Agendamento.objects.create(
            agent_template=agente,
            nome="Pendente",
            gatilho_tipo="CRON",
            dias_semana="1",
            hora=12,
            minuto=0,
            prompt="X",
        )

        client = Client()
        assert client.login(username="user", password="senha123")

        resp = client.get(reverse("interface_no_code:dashboard_tarefas"))
        assert resp.status_code == 200
        conteudo = resp.content.decode()

        # Verde para COMPLETED
        assert "Concluída" in conteudo
        assert "bg-success" in conteudo or "success" in conteudo.lower()

        # Vermelho para FAILED
        assert "Falhou" in conteudo
        assert "bg-error" in conteudo or "error" in conteudo.lower()

        # Amarelo para RUNNING
        assert "Executando" in conteudo
        assert "bg-warning" in conteudo or "warning" in conteudo.lower()

        # Cinza para PENDING/sem execução
        assert "Pendente" in conteudo
        assert "bg-gray" in conteudo or "text-on-surface-variant" in conteudo
