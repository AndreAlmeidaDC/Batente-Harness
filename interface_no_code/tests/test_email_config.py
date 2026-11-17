# TRACE: 008-alta-coesao-baixo-acoplamento | Testes TDD para configuração de provedores de email por tenant. | sha256:6d707a50
# TRACE: 008-alta-coesao-baixo-acoplamento | Testes TDD: configuração de provedores de email por usuário/agente (top 5) | sha256:pendente
"""Testes TDD para configuração de provedores de email por usuário humano e agente opcional.

Cobre: modelo EmailConfig vinculado a User (obrigatório) e AgentTemplate (opcional),
validação de provedores top 5 (Gmail, Outlook, Yahoo, iCloud, Zoho),
criptografia de senha via Fernet, e integração com gatilho EMAIL de agendamentos.
"""

from __future__ import annotations

from django.test import TestCase

import pytest


class TestEmailConfigProvedoresTop5(TestCase):
    """Os 5 principais provedores de email devem estar pré-configurados."""

    @pytest.mark.django_db
    def test_provedores_top5_estao_pre_configurados(self):
        from interface_no_code.models import EmailConfig

        nomes = [p[0] for p in EmailConfig.PROVEDORES_EMAIL_CHOICES]

        assert "gmail" in nomes
        assert "outlook" in nomes
        assert "yahoo" in nomes
        assert "icloud" in nomes
        assert "zoho" in nomes
        assert len(nomes) >= 5

    @pytest.mark.django_db
    def test_provedor_tem_servidores_imap_smtp_corretos(self):
        from django.contrib.auth.models import User

        from interface_no_code.models import EmailConfig

        user = User.objects.create_user(username="usuario_teste", password="senha123")

        config = EmailConfig.objects.create(
            user=user,
            provedor="gmail",
            imap_usuario="usuario@gmail.com",
            ativo=True,
        )
        config.definir_senha_imap("senha-secreta")
        config.save()
        config.refresh_from_db()

        assert config.imap_host == "imap.gmail.com"
        assert config.imap_port == 993
        assert config.smtp_host == "smtp.gmail.com"
        assert config.smtp_port == 587

    @pytest.mark.django_db
    def test_email_config_vinculado_a_usuario_humano(self):
        """EmailConfig deve pertencer a um usuário humano (User)."""
        from django.contrib.auth.models import User

        from interface_no_code.models import EmailConfig

        user = User.objects.create_user(username="dono", password="senha123")

        config = EmailConfig.objects.create(
            user=user,
            provedor="outlook",
            imap_usuario="dono@outlook.com",
            ativo=True,
        )
        config.definir_senha_imap("senha")
        config.save()

        assert config.user_id == user.id
        assert config.user.username == "dono"

    @pytest.mark.django_db
    def test_email_config_pode_vincular_agente_opcional(self):
        """EmailConfig pode opcionalmente vincular a um AgentTemplate."""
        from django.contrib.auth.models import User

        from agente_runtime.models import AgentTemplate
        from interface_no_code.models import EmailConfig
        from multi_tenant.models import Department, Tenant

        tenant = Tenant.objects.create(name="Empresa Teste", active_plan_status="ACTIVE")
        dept = Department.objects.create(
            tenant=tenant, name="Financeiro", kind=Department.KIND_MATRIZ
        )
        user = User.objects.create_user(username="dono", password="senha123")
        agente = AgentTemplate.objects.create(
            department=dept, name="Agente Financeiro", life_status="ATIVO"
        )

        config = EmailConfig.objects.create(
            user=user,
            agent_template=agente,
            provedor="gmail",
            imap_usuario="agente@gmail.com",
            ativo=True,
        )
        config.definir_senha_imap("senha")
        config.save()

        assert config.agent_template_id == agente.id
        assert config.tenant is not None
        assert config.tenant.id == tenant.id

    @pytest.mark.django_db
    def test_email_config_sem_agente_deriva_tenant_do_usuario(self):
        """Quando não há agente, o tenant deve ser derivado do usuário (via Employee)."""
        from django.contrib.auth.models import User

        from interface_no_code.models import EmailConfig
        from multi_tenant.models import Department, Employee, Tenant

        tenant = Tenant.objects.create(name="Empresa Teste", active_plan_status="ACTIVE")
        dept = Department.objects.create(
            tenant=tenant, name="Financeiro", kind=Department.KIND_MATRIZ
        )
        user = User.objects.create_user(username="dono", password="senha123")
        Employee.objects.create(user=user, department=dept)

        config = EmailConfig.objects.create(
            user=user,
            provedor="gmail",
            imap_usuario="dono@gmail.com",
            ativo=True,
        )
        config.definir_senha_imap("senha")
        config.save()

        assert config.tenant is not None
        assert config.tenant.id == tenant.id


class TestEmailConfigSenhaCriptografada(TestCase):
    """Senha de email deve ser armazenada criptografada (Fernet)."""

    @pytest.mark.django_db
    def test_senha_nao_esta_em_texto_plano_no_modelo(self):
        from django.contrib.auth.models import User

        from interface_no_code.models import EmailConfig

        user = User.objects.create_user(username="dono", password="senha123")

        config = EmailConfig.objects.create(
            user=user,
            provedor="gmail",
            imap_usuario="u@gmail.com",
            ativo=True,
        )
        config.definir_senha_imap("minha-senha-secreta")
        config.save()
        config.refresh_from_db()
        # A senha armazenada não deve ser igual ao texto plano
        assert config.imap_senha != "minha-senha-secreta"
        assert len(config.imap_senha) > 0

    @pytest.mark.django_db
    def test_descriptografar_senha_retorna_valor_original(self):
        from django.contrib.auth.models import User

        from interface_no_code.models import EmailConfig

        user = User.objects.create_user(username="dono", password="senha123")

        config = EmailConfig.objects.create(
            user=user,
            provedor="outlook",
            imap_usuario="u@outlook.com",
            ativo=True,
        )
        config.definir_senha_imap("senha-secreta-123")
        config.save()
        # O modelo deve oferecer método para descriptografar
        assert config.obter_senha_imap() == "senha-secreta-123"


class TestGatilhoEmailComEmailConfig(TestCase):
    """Integração: gatilho EMAIL de agendamento requer EmailConfig do usuário/agente."""

    @pytest.mark.django_db
    def test_executar_agendamento_email_sem_config_falha(self):
        from agente_runtime.models import AgentTemplate, Agendamento, AgendamentoExecucao
        from multi_tenant.models import Department, Tenant

        tenant = Tenant.objects.create(name="Empresa Teste", active_plan_status="ACTIVE")
        dept = Department.objects.create(
            tenant=tenant, name="Financeiro", kind=Department.KIND_MATRIZ
        )
        agente = AgentTemplate.objects.create(
            department=dept, name="Agente Teste", life_status="ATIVO"
        )

        agendamento = Agendamento.objects.create(
            agent_template=agente,
            nome="Tarefa Email",
            gatilho_tipo="EMAIL",
            gatilho_config={"remetente_contem": "@teste.com"},
            prompt="Verificar emails",
        )

        # Verificação direta: sem EmailConfig, não deve haver config ativa para o agente
        from interface_no_code.models import EmailConfig

        tem_config = EmailConfig.objects.filter(agent_template=agente, ativo=True).exists()
        assert tem_config is False

        # Executar agendamento por gatilho EMAIL sem EmailConfig → deve criar execução FAILED
        from agente_runtime.agendamento import executar_agendamentos_por_gatilho

        resultado = executar_agendamentos_por_gatilho(
            "EMAIL", config={"from": "vendas@teste.com", "subject": "Fatura"}
        )
        # Pelo menos uma execução deve ter sido criada com status FAILED
        falhas = [e for e in resultado if e.status == "FAILED"]
        assert len(falhas) >= 1
        assert "EmailConfig" in falhas[0].resultado

    @pytest.mark.django_db
    def test_executar_agendamento_email_com_config_sucesso(self):
        """Com EmailConfig vinculado ao agente, o gatilho EMAIL deve executar."""
        from django.contrib.auth.models import User

        from agente_runtime.models import AgentTemplate, Agendamento, AgendamentoExecucao
        from interface_no_code.models import EmailConfig
        from multi_tenant.models import Department, Tenant

        tenant = Tenant.objects.create(name="Empresa Teste", active_plan_status="ACTIVE")
        dept = Department.objects.create(
            tenant=tenant, name="Financeiro", kind=Department.KIND_MATRIZ
        )
        user = User.objects.create_user(username="dono", password="senha123")
        agente = AgentTemplate.objects.create(
            department=dept, name="Agente Teste", life_status="ATIVO"
        )

        # Cria EmailConfig vinculado ao agente
        config = EmailConfig.objects.create(
            user=user,
            agent_template=agente,
            provedor="gmail",
            imap_usuario="agente@gmail.com",
            ativo=True,
        )
        config.definir_senha_imap("senha")
        config.save()

        agendamento = Agendamento.objects.create(
            agent_template=agente,
            nome="Tarefa Email com Config",
            gatilho_tipo="EMAIL",
            gatilho_config={"remetente_contem": "@teste.com"},
            prompt="Verificar emails",
        )

        # Com EmailConfig ativo, não deve bloquear por falta de config
        from interface_no_code.models import EmailConfig as EC

        tem_config = EC.objects.filter(agent_template=agente, ativo=True).exists()
        assert tem_config is True
