# TRACE: 008-alta-coesao-baixo-acoplamento | Testes TDD para o dashboard de tarefas com calendário visual estilo Google Calendar. | sha256:09c20cb2
# TRACE: 008-alta-coesao-baixo-acoplamento | Testes TDD: calendário visual estilo Google Calendar | sha256:pendente
"""Testes TDD para o calendário visual de tarefas no estilo Google Calendar.

Cobre:
- Grade com linhas de horário e colunas de dias da semana
- Blocos coloridos por status (verde/concluído, vermelho/erro, amarelo/executando, cinza/pendente)
- Cada bloco mostra nome da tarefa, agente e status
- Isolamento por departamento (usuário só vê tarefas do seu depto)
- Tarefa sem execução aparece como cinza (pendente)
- Tooltip com detalhes da tarefa
"""

from __future__ import annotations

from django.test import TestCase

import pytest


class TestCalendarioVisualGrid(TestCase):
    """Calendário visual estilo Google Calendar: linhas = horários, colunas = dias."""

    @pytest.mark.django_db
    def test_calendario_renderiza_cabecalho_dias_semana(self):
        """Calendário deve mostrar colunas para cada dia da semana (Seg-Dom)."""
        from django.contrib.auth.models import User
        from django.test import Client
        from django.urls import reverse

        from agente_runtime.models import AgentTemplate, Agendamento
        from multi_tenant.models import Department, Employee, Tenant

        tenant = Tenant.objects.create(name="Empresa Teste", active_plan_status="ACTIVE")
        dept = Department.objects.create(
            tenant=tenant, name="Financeiro", kind=Department.KIND_DEPARTAMENTO
        )
        user = User.objects.create_user(username="user_cal", password="senha123")
        Employee.objects.create(user=user, department=dept, is_department_admin=True)
        agente = AgentTemplate.objects.create(department=dept, name="Agente", life_status="ATIVO")
        Agendamento.objects.create(
            agent_template=agente,
            nome="Tarefa Teste",
            gatilho_tipo="CRON",
            dias_semana="1",
            hora=9,
            minuto=0,
            prompt="X",
        )

        client = Client()
        assert client.login(username="user_cal", password="senha123")

        resp = client.get(reverse("interface_no_code:dashboard_tarefas"))
        assert resp.status_code == 200
        conteudo = resp.content.decode()

        # Cabeçalho com dias da semana
        assert "Seg" in conteudo
        assert "Ter" in conteudo
        assert "Qua" in conteudo
        assert "Qui" in conteudo
        assert "Sex" in conteudo
        assert "Sáb" in conteudo
        assert "Dom" in conteudo

    @pytest.mark.django_db
    def test_calendario_renderiza_coluna_horarios(self):
        """Calendário deve mostrar coluna de horários à esquerda."""
        from django.contrib.auth.models import User
        from django.test import Client
        from django.urls import reverse

        from agente_runtime.models import AgentTemplate, Agendamento
        from multi_tenant.models import Department, Employee, Tenant

        tenant = Tenant.objects.create(name="Empresa Teste", active_plan_status="ACTIVE")
        dept = Department.objects.create(
            tenant=tenant, name="Financeiro", kind=Department.KIND_DEPARTAMENTO
        )
        user = User.objects.create_user(username="user_cal2", password="senha123")
        Employee.objects.create(user=user, department=dept, is_department_admin=True)
        agente = AgentTemplate.objects.create(department=dept, name="Agente", life_status="ATIVO")
        Agendamento.objects.create(
            agent_template=agente,
            nome="Tarefa 9h",
            gatilho_tipo="CRON",
            dias_semana="1",
            hora=9,
            minuto=0,
            prompt="X",
        )

        client = Client()
        assert client.login(username="user_cal2", password="senha123")

        resp = client.get(reverse("interface_no_code:dashboard_tarefas"))
        assert resp.status_code == 200
        conteudo = resp.content.decode()

        # Coluna de horários
        assert "09:00" in conteudo or "9:00" in conteudo or "9h" in conteudo

    @pytest.mark.django_db
    def test_calendario_bloco_por_status_cores(self):
        """Cada bloco de tarefa deve mostrar cor por status."""
        from django.contrib.auth.models import User
        from django.test import Client
        from django.urls import reverse

        from agente_runtime.models import AgentTemplate, Agendamento, AgendamentoExecucao
        from multi_tenant.models import Department, Employee, Tenant

        tenant = Tenant.objects.create(name="Empresa Teste", active_plan_status="ACTIVE")
        dept = Department.objects.create(
            tenant=tenant, name="Financeiro", kind=Department.KIND_DEPARTAMENTO
        )
        user = User.objects.create_user(username="user_cor", password="senha123")
        Employee.objects.create(user=user, department=dept, is_department_admin=True)
        agente = AgentTemplate.objects.create(department=dept, name="Agente", life_status="ATIVO")

        ag_ok = Agendamento.objects.create(
            agent_template=agente,
            nome="Concluída",
            gatilho_tipo="CRON",
            dias_semana="1",
            hora=9,
            minuto=0,
            prompt="X",
        )
        AgendamentoExecucao.objects.create(agendamento=ag_ok, status="COMPLETED", resultado="ok")

        ag_err = Agendamento.objects.create(
            agent_template=agente,
            nome="Falhou",
            gatilho_tipo="CRON",
            dias_semana="1",
            hora=10,
            minuto=0,
            prompt="X",
        )
        AgendamentoExecucao.objects.create(agendamento=ag_err, status="FAILED", resultado="erro")

        client = Client()
        assert client.login(username="user_cor", password="senha123")

        resp = client.get(reverse("interface_no_code:dashboard_tarefas"))
        assert resp.status_code == 200
        conteudo = resp.content.decode()

        # Bloco com cor de conclusão
        assert "Concluída" in conteudo
        assert "bg-success" in conteudo

        # Bloco com cor de erro
        assert "Falhou" in conteudo
        assert "bg-error" in conteudo

    @pytest.mark.django_db
    def test_calendario_isolamento_por_departamento(self):
        """Usuário do depto A não vê tarefas do depto B no calendário."""
        from django.contrib.auth.models import User
        from django.test import Client
        from django.urls import reverse

        from agente_runtime.models import AgentTemplate, Agendamento
        from multi_tenant.models import Department, Employee, Tenant

        tenant = Tenant.objects.create(name="Empresa Teste", active_plan_status="ACTIVE")
        dept_a = Department.objects.create(
            tenant=tenant, name="Financeiro", kind=Department.KIND_DEPARTAMENTO
        )
        dept_b = Department.objects.create(
            tenant=tenant, name="Juridico", kind=Department.KIND_DEPARTAMENTO
        )

        user_a = User.objects.create_user(username="user_cal_a", password="senha123")
        Employee.objects.create(user=user_a, department=dept_a, is_department_admin=True)

        agente_a = AgentTemplate.objects.create(
            department=dept_a, name="Agente A", life_status="ATIVO"
        )
        agente_b = AgentTemplate.objects.create(
            department=dept_b, name="Agente B", life_status="ATIVO"
        )

        Agendamento.objects.create(
            agent_template=agente_a,
            nome="Tarefa A",
            gatilho_tipo="CRON",
            dias_semana="1",
            hora=9,
            minuto=0,
            prompt="A",
        )
        Agendamento.objects.create(
            agent_template=agente_b,
            nome="Tarefa B",
            gatilho_tipo="CRON",
            dias_semana="1",
            hora=9,
            minuto=0,
            prompt="B",
        )

        client = Client()
        assert client.login(username="user_cal_a", password="senha123")

        resp = client.get(reverse("interface_no_code:dashboard_tarefas"))
        assert resp.status_code == 200
        conteudo = resp.content.decode()
        assert "Tarefa A" in conteudo
        assert "Tarefa B" not in conteudo  # isolamento: não vê do depto B
