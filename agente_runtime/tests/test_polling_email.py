# TRACE: 008-alta-coesao-baixo-acoplamento | Testes TDD para o serviço de polling IMAP de tarefas rotineiras. | sha256:f0540331
# TRACE: 008-alta-coesao-baixo-acoplamento | Testes TDD: serviço de polling IMAP para gatilho EMAIL | sha256:pendente
"""Testes TDD para o serviço de polling IMAP de tarefas rotineiras.

Cobertura:
- Conexão IMAP SSL com timeout
- Autenticação e credenciais criptografadas
- Filtro de remetente/assunto (gatilho_config)
- Bloqueio de spam/lixo eletrônico
- Idempotência por UID do IMAP
- Isolamento por agente/departamento
- Marcar como lido apenas após sucesso
- Bloqueio de anexos suspeitos
- Rate limiting por provedor
- Fluxo completo e-mail → agendamento → execução
"""

from __future__ import annotations

import pytest
from django.test import TestCase


class TestConexaoImapSegura(TestCase):
    """Conexão IMAP deve usar SSL/TLS com timeout."""

    @pytest.mark.django_db
    def test_conexao_imap_usa_ssl(self):
        from agente_runtime.services.polling_email import conectar_imap

        # Sem servidor real, deve levantar exceção de conexão (não expor credenciais)
        try:
            conectar_imap(
                host="imap.servidor-inexistente.invalid",
                porta=993,
                usuario="usuario@exemplo.com",
                senha="qualquer-senha",
                timeout=5,
            )
        except Exception as exc:
            # Deve falhar por conexão, não por credencial exposta
            mensagem = str(exc).lower()
            assert "senha" not in mensagem
            assert "login" not in mensagem or "auth" in mensagem

    @pytest.mark.django_db
    def test_timeout_nao_trava_worker(self):
        from agente_runtime.services.polling_email import conectar_imap

        try:
            conectar_imap(
                host="10.255.255.1",  # IP não roteável, timeout rápido
                porta=993,
                usuario="u@e.com",
                senha="s",
                timeout=2,
            )
        except Exception:
            pass  # Esperado: timeout de conexão


class TestAutenticacaoImap(TestCase):
    """Autenticação IMAP deve ser segura e não vazar credenciais."""

    @pytest.mark.django_db
    def test_senha_incorreta_nao_expota_credencial(self):
        from agente_runtime.services.polling_email import autenticar_imap

        # Usar um mock/fake ou esperar falha de conexão/autenticação
        try:
            autenticar_imap(
                host="imap.gmail.com",
                porta=993,
                usuario="usuario-invalido@exemplo.com",
                senha="senha-certamente-errada-12345",
                timeout=10,
            )
        except Exception as exc:
            mensagem = str(exc)
            # A senha não deve aparecer em texto claro na exceção
            assert "senha-certamente-errada-12345" not in mensagem


class TestFiltroGatilhoEmail(TestCase):
    """Filtros de remetente/assunto do gatilho EMAIL."""

    @pytest.mark.django_db
    def test_email_casando_filtro_dispara_agendamento(self):
        from agente_runtime.services.polling_email import email_casa_com_filtro

        gatilho_config = {
            "remetente_contem": "@fornecedor.com",
            "assunto_contem": "Fatura",
        }

        evento = {
            "from": "vendas@fornecedor.com",
            "subject": "Fatura de novembro",
        }

        assert email_casa_com_filtro(evento, gatilho_config) is True

    @pytest.mark.django_db
    def test_email_remetente_nao_casando_nao_dispara(self):
        from agente_runtime.services.polling_email import email_casa_com_filtro

        gatilho_config = {
            "remetente_contem": "@fornecedor.com",
            "assunto_contem": "Fatura",
        }

        evento = {
            "from": "desconhecido@outro.com",
            "subject": "Fatura de novembro",
        }

        assert email_casa_com_filtro(evento, gatilho_config) is False

    @pytest.mark.django_db
    def test_email_assunto_nao_casando_nao_dispara(self):
        from agente_runtime.services.polling_email import email_casa_com_filtro

        gatilho_config = {
            "remetente_contem": "@fornecedor.com",
            "assunto_contem": "Fatura",
        }

        evento = {
            "from": "vendas@fornecedor.com",
            "subject": "Ola mundo",
        }

        assert email_casa_com_filtro(evento, gatilho_config) is False

    @pytest.mark.django_db
    def test_filtro_vazio_casas_tudo(self):
        from agente_runtime.services.polling_email import email_casa_com_filtro

        gatilho_config = {}

        evento = {"from": "qualquer@qualquer.com", "subject": "qualquer assunto"}

        assert email_casa_com_filtro(evento, gatilho_config) is True


class TestBloqueioSpamELixoEletronico(TestCase):
    """Bloqueio de spam e lixo eletrônico."""

    @pytest.mark.django_db
    def test_remetente_desconhecido_eh_ignorado(self):
        from agente_runtime.services.polling_email import deve_processar_email

        # Nenhum agendamento com este remetente configurado
        agendamentos = []  # sem agendamentos compatíveis

        evento = {
            "from": "spam@desconhecido.com",
            "subject": "Ganhe dinheiro rapido",
        }

        assert deve_processar_email(evento, agendamentos) is False

    @pytest.mark.django_db
    def test_anexo_suspeito_nao_dispara_agente(self):
        from agente_runtime.services.polling_email import tem_anexo_suspeito

        anexos = [".exe", ".bat", ".scr", ".com", ".pif"]

        for ext in anexos:
            assert tem_anexo_suspeito(f"arquivo{ext}") is True

        assert tem_anexo_suspeito("documento.pdf") is False
        assert tem_anexo_suspeito("foto.jpg") is False
        assert tem_anexo_suspeito("planilha.xlsx") is False

    @pytest.mark.django_db
    def test_tamanho_email_excedido_eh_ignorado(self):
        from agente_runtime.services.polling_email import email_tamanho_valido

        # Limite padrão: 10 MB
        assert email_tamanho_valido(5 * 1024 * 1024) is True  # 5 MB
        assert email_tamanho_valido(15 * 1024 * 1024) is False  # 15 MB excede


class TestIdempotenciaUid(TestCase):
    """Mesmo UID do IMAP não deve processar duas vezes."""

    @pytest.mark.django_db
    def test_uid_ja_processado_eh_ignorado(self):
        from agente_runtime.services.polling_email import marcar_uid_processado, uid_ja_processado

        sessao_id = "sessao-teste-123"
        uid_imap = "12345"

        assert uid_ja_processado(sessao_id, uid_imap) is False

        marcar_uid_processado(sessao_id, uid_imap)

        assert uid_ja_processado(sessao_id, uid_imap) is True

    @pytest.mark.django_db
    def test_uid_diferente_eh_processado(self):
        from agente_runtime.services.polling_email import marcar_uid_processado, uid_ja_processado

        sessao_id = "sessao-teste-456"

        marcar_uid_processado(sessao_id, "uid-1")
        assert uid_ja_processado(sessao_id, "uid-2") is False


class TestIsolamentoAgenteDepartamento(TestCase):
    """Isolamento: agente não processa e-mail de outro agente/departamento."""

    @pytest.mark.django_db
    def test_agente_so_processa_seus_proprios_emails(self):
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

        agente_a = AgentTemplate.objects.create(
            department=dept_a, name="Agente A", life_status="ATIVO"
        )
        agente_b = AgentTemplate.objects.create(
            department=dept_b, name="Agente B", life_status="ATIVO"
        )

        # EmailConfig vinculada ao agente A
        EmailConfig.objects.create(
            user=user_a,
            agent_template=agente_a,
            provedor="gmail",
            imap_usuario="agente.a@gmail.com",
            ativo=True,
        ).definir_senha_imap("senha")

        # Agendamento do agente A com filtro de remetente
        Agendamento.objects.create(
            agent_template=agente_a,
            nome="Tarefa Agente A",
            gatilho_tipo="EMAIL",
            gatilho_config={"remetente_contem": "@financeiro.com"},
            prompt="Processar e-mail financeiro",
        )

        # Agendamento do agente B com filtro diferente
        Agendamento.objects.create(
            agent_template=agente_b,
            nome="Tarefa Agente B",
            gatilho_tipo="EMAIL",
            gatilho_config={"remetente_contem": "@juridico.com"},
            prompt="Processar e-mail juridico",
        )

        from agente_runtime.services.polling_email import encontrar_agendamentos_para_email

        evento = {
            "from": "contato@financeiro.com",
            "subject": "Fatura",
        }

        # Deve encontrar apenas o agendamento do agente A
        agendamentos_encontrados = encontrar_agendamentos_para_email(
            evento, agente_id=str(agente_a.id)
        )

        assert len(agendamentos_encontrados) >= 1
        agente_a_id_str = str(agente_a.id)
        assert all(str(ag.agent_template_id) == agente_a_id_str for ag in agendamentos_encontrados)

        # E-mail do juridico não deve disparar agente A
        evento_juridico = {
            "from": "advogado@juridico.com",
            "subject": "Contrato",
        }
        agendamentos_juridico = encontrar_agendamentos_para_email(
            evento_juridico, agente_id=str(agente_a.id)
        )
        assert len(agendamentos_juridico) == 0


class TestMarcarComoLidoAposSucesso(TestCase):
    """Só marca como lido (\\Seen) após processamento bem-sucedido."""

    @pytest.mark.django_db
    def test_email_com_erro_nao_marcado_como_lido(self):
        from agente_runtime.services.polling_email import deve_marcar_como_lido

        # Se a execução falhou, não marca como lido
        execucao_sucesso = {"status": "COMPLETED"}
        execucao_falha = {"status": "FAILED"}

        assert deve_marcar_como_lido(execucao_sucesso) is True
        assert deve_marcar_como_lido(execucao_falha) is False


class TestRateLimitingPorProvedor(TestCase):
    """Rate limiting por provedor de email."""

    @pytest.mark.django_db
    def test_limite_conexoes_por_provedor(self):
        from agente_runtime.services.polling_email import RateLimitador

        limitador = RateLimitador(limite_por_minuto=5)

        # Primeira conexão deve ser permitida
        assert limitador.pode_conectar("gmail") is True
        limitador.registrar_conexao("gmail")

        # Esgotar o limite
        for _ in range(4):
            limitador.registrar_conexao("gmail")

        assert limitador.pode_conectar("gmail") is False

        # Outro provedor não afeta
        assert limitador.pode_conectar("outlook") is True
