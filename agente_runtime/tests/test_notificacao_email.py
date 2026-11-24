# TRACE: 008-alta-coesao-baixo-acoplamento | Testes TDD para notificações de falha por e-mail em tarefas rotineiras. | sha256:822a30c9
# TRACE: 008-alta-coesao-baixo-acoplamento | Testes TDD: notificação de falha por e-mail | sha256:pendente
"""Testes TDD para notificações de falha por e-mail em tarefas rotineiras.

Cobre:
- Notificação enviada quando tarefa esgota todas as tentativas
- E-mail contém detalhes da tarefa (nome, agente, erro, etc.)
- Notificação só enviada se houver EmailConfig configurada
- Notificação enviada para o usuário vinculado ao agente
- Não envia notificação se tarefa tiver sucesso
- Não envia notificação se ainda houver tentativas restantes
"""

from __future__ import annotations

import pytest
from django.test import TestCase


class TestNotificacaoFalhaEmail(TestCase):
    """Notificações de falha por e-mail para tarefas rotineiras."""

    @pytest.mark.django_db
    def test_notificacao_enviada_quando_tarefa_falha(self):
        """Quando uma tarefa esgota todas as tentativas, deve enviar e-mail de notificação."""
        from django.contrib.auth.models import User
        from django.core.mail import outbox

        from agente_runtime.models import Agendamento, AgendamentoExecucao, AgentTemplate
        from interface_no_code.models import EmailConfig
        from multi_tenant.models import Department, Employee, Tenant

        tenant = Tenant.objects.create(name="Empresa Teste", active_plan_status="ACTIVE")
        dept = Department.objects.create(
            tenant=tenant, name="Financeiro", kind=Department.KIND_DEPARTAMENTO
        )
        user = User.objects.create_user(
            username="user_fail", password="senha123", email="user.fail@empresa.com"
        )
        Employee.objects.create(user=user, department=dept, is_department_admin=True)
        agente = AgentTemplate.objects.create(
            department=dept, name="Agente Falha", life_status="ATIVO"
        )
        EmailConfig.objects.create(
            user=user,
            agent_template=agente,
            provedor="gmail",
            imap_usuario="agente@gmail.com",
            ativo=True,
        ).definir_senha_imap("senha")

        agendamento = Agendamento.objects.create(
            agent_template=agente,
            nome="Tarefa que Falha",
            gatilho_tipo="CRON",
            dias_semana="1",
            hora=9,
            minuto=0,
            prompt="Tarefa que sempre falha",
            max_tentativas=3,
        )

        # Cria execução falhada
        execucao = AgendamentoExecucao.objects.create(
            agendamento=agendamento,
            status="FAILED",
            resultado="Erro: conexão com servidor expirou",
        )
        agendamento.falhas_consecutivas = 3
        agendamento.tentativa_atual = 3
        agendamento.save()

        from agente_runtime.services.notificacao_email import enviar_notificacao_falha

        # Deve enviar e-mail
        resultado = enviar_notificacao_falha(agendamento, execucao)
        assert resultado is True

        # Deve ter enviado um e-mail
        assert len(outbox) == 1
        email = outbox[0]
        assert "Tarefa que Falha" in email.subject
        assert "Falhou" in email.subject or "falha" in email.subject.lower()
        assert "Falha" in email.body or "erro" in email.body.lower()
        assert user.email in [r for r in email.to] or user.email in email.to

    @pytest.mark.django_db
    def test_nao_envia_notificacao_se_tarefa_sucesso(self):
        """Não deve enviar e-mail se a tarefa teve sucesso."""
        from django.contrib.auth.models import User
        from django.core.mail import outbox

        from agente_runtime.models import Agendamento, AgendamentoExecucao, AgentTemplate
        from interface_no_code.models import EmailConfig
        from multi_tenant.models import Department, Employee, Tenant

        tenant = Tenant.objects.create(name="Empresa Teste", active_plan_status="ACTIVE")
        dept = Department.objects.create(
            tenant=tenant, name="Financeiro", kind=Department.KIND_DEPARTAMENTO
        )
        user = User.objects.create_user(
            username="user_ok", password="senha123", email="user.ok@empresa.com"
        )
        Employee.objects.create(user=user, department=dept, is_department_admin=True)
        agente = AgentTemplate.objects.create(
            department=dept, name="Agente Ok", life_status="ATIVO"
        )
        EmailConfig.objects.create(
            user=user,
            agent_template=agente,
            provedor="gmail",
            imap_usuario="agente@gmail.com",
            ativo=True,
        ).definir_senha_imap("senha")

        agendamento = Agendamento.objects.create(
            agent_template=agente,
            nome="Tarefa OK",
            gatilho_tipo="CRON",
            dias_semana="1",
            hora=9,
            minuto=0,
            prompt="Tarefa que sempre funciona",
        )

        # Execução bem-sucedida
        execucao = AgendamentoExecucao.objects.create(
            agendamento=agendamento,
            status="COMPLETED",
            resultado="ok",
        )

        from agente_runtime.services.notificacao_email import enviar_notificacao_falha

        # Não deve enviar e-mail
        resultado = enviar_notificacao_falha(agendamento, execucao)
        assert resultado is False
        assert len(outbox) == 0

    @pytest.mark.django_db
    def test_nao_envia_notificacao_sem_email_config(self):
        """Não deve enviar e-mail se não houver EmailConfig configurada."""
        from django.contrib.auth.models import User
        from django.core.mail import outbox

        from agente_runtime.models import Agendamento, AgendamentoExecucao, AgentTemplate
        from multi_tenant.models import Department, Employee, Tenant

        tenant = Tenant.objects.create(name="Empresa Sem Email", active_plan_status="ACTIVE")
        dept = Department.objects.create(
            tenant=tenant, name="Financeiro", kind=Department.KIND_DEPARTAMENTO
        )
        user = User.objects.create_user(
            username="user_noemail", password="senha123", email="user.noemail@empresa.com"
        )
        Employee.objects.create(user=user, department=dept, is_department_admin=True)
        agente = AgentTemplate.objects.create(
            department=dept, name="Agente Sem Email", life_status="ATIVO"
        )
        # NÃO cria EmailConfig

        agendamento = Agendamento.objects.create(
            agent_template=agente,
            nome="Tarefa Sem Email",
            gatilho_tipo="CRON",
            dias_semana="1",
            hora=9,
            minuto=0,
            prompt="Tarefa sem email",
            max_tentativas=3,
        )

        execucao = AgendamentoExecucao.objects.create(
            agendamento=agendamento,
            status="FAILED",
            resultado="Erro de teste",
        )

        from agente_runtime.services.notificacao_email import enviar_notificacao_falha

        # Não deve enviar e-mail (não há EmailConfig)
        resultado = enviar_notificacao_falha(agendamento, execucao)
        assert resultado is False
        assert len(outbox) == 0

    @pytest.mark.django_db
    def test_notificacao_contem_detalhes_da_tarefa(self):
        """O e-mail de notificação deve conter detalhes da tarefa."""
        from django.contrib.auth.models import User
        from django.core.mail import outbox

        from agente_runtime.models import Agendamento, AgendamentoExecucao, AgentTemplate
        from interface_no_code.models import EmailConfig
        from multi_tenant.models import Department, Employee, Tenant

        tenant = Tenant.objects.create(name="Empresa Teste", active_plan_status="ACTIVE")
        dept = Department.objects.create(
            tenant=tenant, name="Financeiro", kind=Department.KIND_DEPARTAMENTO
        )
        user = User.objects.create_user(
            username="user_detalhe", password="senha123", email="user.detalhe@empresa.com"
        )
        Employee.objects.create(user=user, department=dept, is_department_admin=True)
        agente = AgentTemplate.objects.create(
            department=dept, name="Agente Detalhe", life_status="ATIVO"
        )
        EmailConfig.objects.create(
            user=user,
            agent_template=agente,
            provedor="gmail",
            imap_usuario="agente@gmail.com",
            ativo=True,
        ).definir_senha_imap("senha")

        agendamento = Agendamento.objects.create(
            agent_template=agente,
            nome="Tarefa com Erro Específico",
            gatilho_tipo="CRON",
            dias_semana="1",
            hora=9,
            minuto=0,
            prompt="Tarefa com erro específico de conexão",
            max_tentativas=3,
        )

        execucao = AgendamentoExecucao.objects.create(
            agendamento=agendamento,
            status="FAILED",
            resultado="Erro: conexão com banco de dados expirou após 30 segundos",
        )
        agendamento.falhas_consecutivas = 3
        agendamento.tentativa_atual = 3
        agendamento.save()

        from agente_runtime.services.notificacao_email import enviar_notificacao_falha

        enviar_notificacao_falha(agendamento, execucao)

        assert len(outbox) == 1
        email = outbox[0]
        # Deve conter detalhes da tarefa
        assert (
            "Tarefa com Erro Específico" in email.subject
            or "Tarefa com Erro Específico" in email.body
        )
        # Deve conter o erro
        assert "conexão com banco de dados" in email.body
        assert "30 segundos" in email.body
        assert "departamento" in email.body.lower() or "Financeiro" in email.body

    @pytest.mark.django_db
    def test_nao_envia_notificacao_se_tentativas_nao_esgotaram(self):
        """Não deve enviar e-mail se ainda houver tentativas restantes."""
        from django.contrib.auth.models import User
        from django.core.mail import outbox

        from agente_runtime.models import Agendamento, AgendamentoExecucao, AgentTemplate
        from interface_no_code.models import EmailConfig
        from multi_tenant.models import Department, Employee, Tenant

        tenant = Tenant.objects.create(name="Empresa Tentativa", active_plan_status="ACTIVE")
        dept = Department.objects.create(
            tenant=tenant, name="Financeiro", kind=Department.KIND_DEPARTAMENTO
        )
        user = User.objects.create_user(
            username="user_tent", password="senha123", email="user.tent@empresa.com"
        )
        Employee.objects.create(user=user, department=dept, is_department_admin=True)
        agente = AgentTemplate.objects.create(
            department=dept, name="Agente Tentativa", life_status="ATIVO"
        )
        EmailConfig.objects.create(
            user=user,
            agent_template=agente,
            provedor="gmail",
            imap_usuario="agente@gmail.com",
            ativo=True,
        ).definir_senha_imap("senha")

        agendamento = Agendamento.objects.create(
            agent_template=agente,
            nome="Tarefa com Tentativas",
            gatilho_tipo="CRON",
            dias_semana="1",
            hora=9,
            minuto=0,
            prompt="Tarefa com tentativas restantes",
            max_tentativas=5,
        )

        # Apenas 1 de 3 tentativas esgotadas
        execucao = AgendamentoExecucao.objects.create(
            agendamento=agendamento,
            status="FAILED",
            resultado="Erro temporário",
        )
        agendamento.falhas_consecutivas = 1
        agendamento.tentativa_atual = 1
        agendamento.save()

        from agente_runtime.services.notificacao_email import enviar_notificacao_falha

        # Não deve enviar e-mail (ainda há tentativas)
        resultado = enviar_notificacao_falha(agendamento, execucao)
        assert resultado is False
        assert len(outbox) == 0
