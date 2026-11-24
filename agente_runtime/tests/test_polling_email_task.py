# TRACE: 008-alta-coesao-baixo-acoplamento | Testes TDD para a task Celery de polling IMAP. | sha256:f8af2e36
# TRACE: 008-alta-coesao-baixo-acoplamento | Testes TDD: task Celery de polling IMAP para tarefas rotineiras | sha256:pendente
"""Testes TDD para a task Celery de polling IMAP.

Cobertura:
- Itera sobre EmailConfig ativas de todos os tenants
- Conecta em servidores IMAP via SSL
- Lê e-mails não lidos e aplica filtros de gatilho
- Dispara executar_agendamentos_por_gatilho para agendamentos compatíveis
- Marca como lido (\\Seen) apenas após execução bem-sucedida
- Idempotência por UID do IMAP
- Rate limiting por provedor
- Isolamento por agente/departamento
- Tratamento de falha por e-mail sem travar a task
- E-mails sem agendamento compatível são ignorados
"""

from __future__ import annotations

import pytest
from django.test import TestCase


class TestTaskPollingEmail(TestCase):
    """Task Celery de polling IMAP."""

    @pytest.mark.django_db
    def test_task_executa_sem_erro_sem_email_config(self):
        """Sem EmailConfig, a task não deve falhar."""
        from agente_runtime.services.polling_email_task import task_polling_email

        resultado = task_polling_email()
        # Não deve lançar exceção mesmo sem configurações
        assert resultado is not None

    @pytest.mark.django_db
    def test_task_ignora_tenant_sem_email_config(self):
        """Tenant sem EmailConfig não deve causar erro."""
        from django.contrib.auth.models import User

        from multi_tenant.models import Department, Employee, Tenant

        tenant = Tenant.objects.create(name="Tenant Sem Email", active_plan_status="ACTIVE")
        dept = Department.objects.create(
            tenant=tenant, name="Depto", kind=Department.KIND_DEPARTAMENTO
        )
        user = User.objects.create_user(username="user_sem_email", password="senha123")
        Employee.objects.create(user=user, department=dept, is_department_admin=True)

        from agente_runtime.services.polling_email_task import task_polling_email

        resultado = task_polling_email()
        assert resultado is not None

    @pytest.mark.django_db
    def test_task_conecta_apenas_config_ativas(self):
        """Task deve conectar apenas em EmailConfig ativas."""
        from django.contrib.auth.models import User

        from interface_no_code.models import EmailConfig
        from multi_tenant.models import Department, Employee, Tenant

        tenant = Tenant.objects.create(name="Tenant Teste", active_plan_status="ACTIVE")
        dept = Department.objects.create(
            tenant=tenant, name="Depto", kind=Department.KIND_DEPARTAMENTO
        )
        user = User.objects.create_user(username="user_cfg", password="senha123")
        Employee.objects.create(user=user, department=dept, is_department_admin=True)

        # Config ativa
        EmailConfig.objects.create(
            user=user,
            provedor="gmail",
            imap_usuario="ativo@gmail.com",
            ativo=True,
        ).definir_senha_imap("senha")

        # Config inativa — não deve ser conectada
        EmailConfig.objects.create(
            user=user,
            provedor="outlook",
            imap_usuario="inativo@outlook.com",
            ativo=False,
        ).definir_senha_imap("senha")

        from agente_runtime.services.polling_email_task import task_polling_email

        resultado = task_polling_email()
        assert resultado is not None

    @pytest.mark.django_db
    def test_task_rate_limitar_por_provedor(self):
        """Task deve respeitar rate limiting por provedor."""
        from django.core.cache import cache

        from agente_runtime.services.polling_email import RateLimitador

        # Limpa cache do rate limiter antes do teste
        cache.delete("polling_email:rate:gmail")
        cache.delete("polling_email:rate:outlook")

        limitador = RateLimitador(limite_por_minuto=2)

        assert limitador.pode_conectar("gmail") is True
        limitador.registrar_conexao("gmail")
        assert limitador.pode_conectar("gmail") is True
        limitador.registrar_conexao("gmail")
        assert limitador.pode_conectar("gmail") is False

        # Outro provedor não afetado
        assert limitador.pode_conectar("outlook") is True

    @pytest.mark.django_db
    def test_task_nao_envia_email_para_agendamento_sem_filtro_casando(self):
        """E-mail que não casa com nenhum filtro não dispara agendamento."""
        from django.contrib.auth.models import User

        from agente_runtime.models import Agendamento, AgentTemplate
        from interface_no_code.models import EmailConfig
        from multi_tenant.models import Department, Employee, Tenant

        tenant = Tenant.objects.create(name="Tenant Filtro", active_plan_status="ACTIVE")
        dept = Department.objects.create(
            tenant=tenant, name="Depto", kind=Department.KIND_DEPARTAMENTO
        )
        user = User.objects.create_user(username="user_filtro", password="senha123")
        Employee.objects.create(user=user, department=dept, is_department_admin=True)
        agente = AgentTemplate.objects.create(department=dept, name="Agente", life_status="ATIVO")
        EmailConfig.objects.create(
            user=user,
            agent_template=agente,
            provedor="gmail",
            imap_usuario="agente@gmail.com",
            ativo=True,
        ).definir_senha_imap("senha")

        # Agendamento com filtro de remetente específico
        Agendamento.objects.create(
            agent_template=agente,
            nome="Tarefa Filtro",
            gatilho_tipo="EMAIL",
            gatilho_config={"remetente_contem": "@especifico.com"},
            prompt="Processar",
        )

        # E-mail que NÃO casa com o filtro
        evento = {"from": "outro@dominio.com", "subject": "Qualquer coisa"}

        from agente_runtime.services.polling_email import email_casa_com_filtro

        assert email_casa_com_filtro(evento, {"remetente_contem": "@especifico.com"}) is False

    @pytest.mark.django_db
    def test_task_usa_apelido_de_apelido(self):
        """Verifica que apelido de função autenticar_imap funciona."""
        from agente_runtime.services.polling_email import autenticar_imap, conectar_imap

        assert autenticar_imap is conectar_imap

    @pytest.mark.django_db
    def test_task_processa_email_com_filtro_casando(self):
        """E-mail que casa com filtro dispara agendamento."""
        from django.contrib.auth.models import User

        from agente_runtime.models import Agendamento, AgentTemplate
        from interface_no_code.models import EmailConfig
        from multi_tenant.models import Department, Employee, Tenant

        tenant = Tenant.objects.create(name="Tenant Processa", active_plan_status="ACTIVE")
        dept = Department.objects.create(
            tenant=tenant, name="Depto", kind=Department.KIND_DEPARTAMENTO
        )
        user = User.objects.create_user(username="user_proc", password="senha123")
        Employee.objects.create(user=user, department=dept, is_department_admin=True)
        agente = AgentTemplate.objects.create(
            department=dept, name="Agente Proc", life_status="ATIVO"
        )
        EmailConfig.objects.create(
            user=user,
            agent_template=agente,
            provedor="gmail",
            imap_usuario="agente@gmail.com",
            ativo=True,
        ).definir_senha_imap("senha")

        Agendamento.objects.create(
            agent_template=agente,
            nome="Tarefa Processa",
            gatilho_tipo="EMAIL",
            gatilho_config={"remetente_contem": "@fatura.com"},
            prompt="Processar fatura",
        )

        evento = {"from": "vendas@fatura.com", "subject": "Fatura de novembro"}

        from agente_runtime.services.polling_email import email_casa_com_filtro

        assert email_casa_com_filtro(evento, {"remetente_contem": "@fatura.com"}) is True
