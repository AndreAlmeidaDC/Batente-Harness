# TRACE: 008-alta-coesao-baixo-acoplamento | Testes TDD para a view de gestão de configurações de email por usuário. | sha256:afa15409
# TRACE: 008-alta-coesao-baixo-acoplamento | Testes TDD: view de gestão de EmailConfig por usuário | sha256:pendente
"""Testes TDD para a view de gestão de configurações de email por usuário.

Cobre: listagem, criação, edição, ativação/desativação e exclusão de
EmailConfig vinculada ao usuário logado, com validação de isolamento
(usuário só vê suas próprias configurações).
"""

from __future__ import annotations

from django.test import TestCase

import pytest


class TestEmailConfigViewList(TestCase):
    """Listagem de EmailConfigs do usuário logado."""

    @pytest.mark.django_db
    def test_listagem_apenas_configuracoes_do_usuario_logado(self):
        from django.contrib.auth.models import User
        from django.test import Client
        from django.urls import reverse

        from multi_tenant.models import Department, Tenant

        tenant = Tenant.objects.create(name="Empresa Teste", active_plan_status="ACTIVE")
        dept = Department.objects.create(
            tenant=tenant, name="Financeiro", kind=Department.KIND_DEPARTAMENTO
        )

        user_a = User.objects.create_user(username="user_a", password="senha123")
        user_b = User.objects.create_user(username="user_b", password="senha123")

        from interface_no_code.models import EmailConfig

        EmailConfig.objects.create(
            user=user_a, provedor="gmail", imap_usuario="a@gmail.com", ativo=True
        ).definir_senha_imap("senha")
        EmailConfig.objects.create(
            user=user_b, provedor="outlook", imap_usuario="b@outlook.com", ativo=False
        ).definir_senha_imap("senha")

        client = Client()
        assert client.login(username="user_a", password="senha123")

        resp = client.get(reverse("interface_no_code:email_config_list"))
        assert resp.status_code == 200
        conteudo = resp.content.decode()
        assert "a@gmail.com" in conteudo
        assert "b@outlook.com" not in conteudo  # isolamento: não vê do user_b


class TestEmailConfigViewCreate(TestCase):
    """Criação de EmailConfig."""

    @pytest.mark.django_db
    def test_criacao_config_gmail(self):
        from django.contrib.auth.models import User
        from django.test import Client
        from django.urls import reverse

        from interface_no_code.models import EmailConfig

        user = User.objects.create_user(username="criador", password="senha123")
        client = Client()
        assert client.login(username="criador", password="senha123")

        resp = client.post(
            reverse("interface_no_code:email_config_novo"),
            {
                "provedor": "gmail",
                "imap_usuario": "meuemail@gmail.com",
                "imap_senha": "minha-senha-secreta",
                "ativo": "on",
            },
        )
        assert resp.status_code == 302  # redirect após sucesso

        config = EmailConfig.objects.get(user=user, provedor="gmail")
        assert config.imap_usuario == "meuemail@gmail.com"
        assert config.ativo is True
        # Senha criptografada, não em texto plano
        assert config.imap_senha != "minha-senha-secreta"
        assert config.obter_senha_imap() == "minha-senha-secreta"


class TestEmailConfigViewEditar(TestCase):
    """Edição de EmailConfig."""

    @pytest.mark.django_db
    def test_edicao_apenas_propria_configuracao(self):
        from django.contrib.auth.models import User
        from django.test import Client
        from django.urls import reverse

        from multi_tenant.models import Department, Tenant

        tenant = Tenant.objects.create(name="Empresa Teste", active_plan_status="ACTIVE")
        dept = Department.objects.create(
            tenant=tenant, name="Financeiro", kind=Department.KIND_DEPARTAMENTO
        )

        user_a = User.objects.create_user(username="user_a", password="senha123")
        user_b = User.objects.create_user(username="user_b", password="senha123")

        from interface_no_code.models import EmailConfig

        config_a = EmailConfig.objects.create(
            user=user_a, provedor="gmail", imap_usuario="a@gmail.com", ativo=True
        )
        config_a.definir_senha_imap("senha")
        config_a.save()

        config_b = EmailConfig.objects.create(
            user=user_b, provedor="outlook", imap_usuario="b@outlook.com", ativo=True
        )
        config_b.definir_senha_imap("senha")
        config_b.save()

        client = Client()
        assert client.login(username="user_a", password="senha123")

        # Tentar editar config do user_b → deve retornar 404
        resp = client.post(
            reverse("interface_no_code:email_config_editar", args=[config_b.id]),
            {
                "provedor": "outlook",
                "imap_usuario": "b2@outlook.com",
                "ativo": "on",
            },
        )
        assert resp.status_code == 404

        # Editar própria config → sucesso
        resp = client.post(
            reverse("interface_no_code:email_config_editar", args=[config_a.id]),
            {
                "provedor": "gmail",
                "imap_usuario": "a2@gmail.com",
                "ativo": "on",
            },
        )
        assert resp.status_code == 302

        config_a.refresh_from_db()
        assert config_a.imap_usuario == "a2@gmail.com"
