# TRACE: 008-alta-coesao-baixo-acoplamento | Testes TDD para isolamento de tarefas dos agentes por departamento. | sha256:c1a2b9e7
# TRACE: 008-alta-coesao-baixo-acoplamento | Testes TDD: isolamento de tarefas por departamento | sha256:pendente
"""Testes TDD para isolamento de tarefas dos agentes por departamento.

Regras de negócio:
- Agentes de um departamento não podem executar tarefas de outros departamentos.
- Usuários de um departamento só veem agendamentos dos agentes do seu departamento.
- Usuários podem visualizar resultados de agentes de outros departamentos (somente leitura).
- Usuários podem fazer solicitação multi-agente (requisição de execução cross-department).
"""

from __future__ import annotations

import pytest
from django.test import TestCase


class TestIsolamentoDepartamentoExecucao(TestCase):
    """Agentes de um departamento não executam tarefas de outro departamento."""

    @pytest.mark.django_db
    def test_agente_nao_executa_tarefa_de_outro_departamento(self):
        from django.contrib.auth.models import User

        from agente_runtime.models import Agendamento, AgentTemplate
        from interface_no_code.models import EmailConfig
        from multi_tenant.models import Department, Employee, Tenant

        # Dois departamentos no mesmo tenant
        tenant = Tenant.objects.create(name="Empresa Teste", active_plan_status="ACTIVE")
        dept_a = Department.objects.create(
            tenant=tenant, name="Financeiro", kind=Department.KIND_DEPARTAMENTO
        )
        dept_b = Department.objects.create(
            tenant=tenant, name="Juridico", kind=Department.KIND_DEPARTAMENTO
        )

        # Usuário do departamento A
        user_a = User.objects.create_user(username="user_a", password="senha123")
        Employee.objects.create(user=user_a, department=dept_a, is_department_admin=True)

        # Agente do departamento B
        agente_b = AgentTemplate.objects.create(
            department=dept_b, name="Agente Juridico", life_status="ATIVO"
        )
        # EmailConfig vinculado ao agente B (para gatilho EMAIL)
        user_b = User.objects.create_user(username="user_b", password="senha123")
        EmailConfig.objects.create(
            user=user_b,
            agent_template=agente_b,
            provedor="gmail",
            imap_usuario="juridico@gmail.com",
            ativo=True,
        ).definir_senha_imap("senha")

        # Agendamento do agente B com gatilho EMAIL
        _agendamento_b = Agendamento.objects.create(
            agent_template=agente_b,
            nome="Tarefa Juridico",
            gatilho_tipo="EMAIL",
            gatilho_config={"remetente_contem": "@juridico.com"},
            prompt="Verificar emails juridicos",
        )

        # O usuário do depto A tenta executar o agendamento do depto B
        # Passando department_id=dept_a, o agendamento do depto B não deve ser executado
        from agente_runtime.agendamento import executar_agendamentos_por_gatilho

        resultado = executar_agendamentos_por_gatilho(
            "EMAIL",
            config={"from": "cliente@juridico.com", "subject": "Contrato"},
            department_id=dept_a.id,
        )
        # Com department_id do depto A, o agendamento do depto B não deve aparecer
        assert len(resultado) == 0

    @pytest.mark.django_db
    def test_agente_executa_tarefa_do_proprio_departamento(self):
        from django.contrib.auth.models import User

        from agente_runtime.models import Agendamento, AgentTemplate
        from interface_no_code.models import EmailConfig
        from multi_tenant.models import Department, Employee, Tenant

        tenant = Tenant.objects.create(name="Empresa Teste", active_plan_status="ACTIVE")
        dept = Department.objects.create(
            tenant=tenant, name="Financeiro", kind=Department.KIND_DEPARTAMENTO
        )

        # Usuário e agente do mesmo departamento
        user = User.objects.create_user(username="user_fin", password="senha123")
        Employee.objects.create(user=user, department=dept, is_department_admin=True)

        agente = AgentTemplate.objects.create(
            department=dept, name="Agente Financeiro", life_status="ATIVO"
        )
        EmailConfig.objects.create(
            user=user,
            agent_template=agente,
            provedor="gmail",
            imap_usuario="financeiro@gmail.com",
            ativo=True,
        ).definir_senha_imap("senha")

        _agendamento = Agendamento.objects.create(
            agent_template=agente,
            nome="Tarefa Financeiro",
            gatilho_tipo="EMAIL",
            gatilho_config={"remetente_contem": "@financeiro.com"},
            prompt="Verificar emails financeiros",
        )

        from agente_runtime.agendamento import executar_agendamentos_por_gatilho

        resultado = executar_agendamentos_por_gatilho(
            "EMAIL", config={"from": "financeiro@empresa.com", "subject": "Fatura"}
        )
        # Com EmailConfig vinculado ao agente do mesmo depto, a execução não deve bloquear por isolamento
        # (pode falhar por falta de provedor LLM, mas não por isolamento de departamento)
        bloqueados_por_isolamento = [
            e
            for e in resultado
            if e.status == "FAILED" and "departamento" in (e.resultado or "").lower()
        ]
        assert len(bloqueados_por_isolamento) == 0


class TestVisualizacaoPorDepartamento(TestCase):
    """Usuários só veem agendamentos do seu departamento."""

    @pytest.mark.django_db
    def test_usuario_ve_apenas_agendamentos_do_seu_departamento(self):
        from django.contrib.auth.models import User

        from agente_runtime.models import Agendamento, AgentTemplate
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

        Agendamento.objects.create(
            agent_template=agente_a,
            nome="Tarefa A",
            gatilho_tipo="CRON",
            dias_semana="1",
            hora=9,
            minuto=0,
            prompt="Tarefa do A",
        )
        Agendamento.objects.create(
            agent_template=agente_b,
            nome="Tarefa B",
            gatilho_tipo="CRON",
            dias_semana="1",
            hora=9,
            minuto=0,
            prompt="Tarefa do B",
        )

        # Filtro por departamento do usuário
        agendamentos_dept_a = Agendamento.objects.filter(agent_template__department=dept_a)
        agendamentos_dept_b = Agendamento.objects.filter(agent_template__department=dept_b)

        nomes_a = {a.nome for a in agendamentos_dept_a}
        nomes_b = {a.nome for a in agendamentos_dept_b}

        assert "Tarefa A" in nomes_a
        assert "Tarefa A" not in nomes_b
        assert "Tarefa B" in nomes_b
        assert "Tarefa B" not in nomes_a


class TestSolicitacaoMultiAgente(TestCase):
    """Usuário pode solicitar execução de agentes de outros departamentos (multi-agente)."""

    @pytest.mark.django_db
    def test_usuario_pode_criar_agendamento_vinculado_agente_outro_departamento(self):
        """Criação de agendamento vinculado a agente de outro departamento é permitida (solicitação)."""
        from django.contrib.auth.models import User

        from agente_runtime.models import Agendamento, AgentTemplate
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

        agente_b = AgentTemplate.objects.create(
            department=dept_b, name="Agente Juridico", life_status="ATIVO"
        )

        # Usuário do depto A cria agendamento vinculado ao agente do depto B (solicitação cross-dept)
        agendamento = Agendamento.objects.create(
            agent_template=agente_b,
            nome="Solicitacao Juridico",
            gatilho_tipo="MANUAL",
            prompt="Solicitar relatorio juridico para o financeiro",
        )

        assert agendamento.agent_template.department_id == dept_b.id
        assert agendamento.agent_template.name == "Agente Juridico"

    @pytest.mark.django_db
    def test_agendamento_multi_agente_preserva_isolamento_de_execucao(self):
        """Execução do agendamento cross-depto só ocorre se o gatilho vier do departamento dono do agente."""
        from django.contrib.auth.models import User

        from agente_runtime.models import Agendamento, AgentTemplate
        from interface_no_code.models import EmailConfig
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

        user_b = User.objects.create_user(username="user_b", password="senha123")
        Employee.objects.create(user=user_b, department=dept_b, is_department_admin=True)

        agente_b = AgentTemplate.objects.create(
            department=dept_b, name="Agente Juridico", life_status="ATIVO"
        )
        EmailConfig.objects.create(
            user=user_b,
            agent_template=agente_b,
            provedor="gmail",
            imap_usuario="juridico@gmail.com",
            ativo=True,
        ).definir_senha_imap("senha")

        # Agendamento do agente B (depto B) criado pelo usuário do depto A (solicitação)
        _agendamento = Agendamento.objects.create(
            agent_template=agente_b,
            nome="Solicitacao Cross-Dept",
            gatilho_tipo="EMAIL",
            gatilho_config={"remetente_contem": "@juridico.com"},
            prompt="Solicitar relatorio",
        )

        # O evento de email chega com remetente do depto B
        from agente_runtime.agendamento import executar_agendamentos_por_gatilho

        resultado = executar_agendamentos_por_gatilho(
            "EMAIL", config={"from": "contato@juridico.com", "subject": "Relatorio"}
        )
        # Como o EmailConfig está vinculado ao agente B (depto B), a execução ocorre
        # (o isolamento é pelo agente, não por quem criou o agendamento)
        assert len(resultado) >= 1
