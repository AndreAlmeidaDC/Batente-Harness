# TRACE: 008-alta-coesao-baixo-acoplamento | Tests do app super_admin. | sha256:f8bbdc22
"""Tests do app super_admin."""

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from multi_tenant.models import Department, Tenant

User = get_user_model()


class SuperAdminPortalTest(TestCase):
    """Testes para o portal do Super Admin."""

    def setUp(self):
        self.client = Client()
        self.super_user = User.objects.create_user(
            username="superadmin",
            email="super@test.com",
            password="testpass123",
            is_staff=True,
            is_superuser=True,
        )
        self.normal_user = User.objects.create_user(
            username="normal",
            email="normal@test.com",
            password="testpass123",
        )
        self.tenant = Tenant.objects.create(name="Empresa Teste")

    def test_portal_requires_super_user(self):
        """Apenas super users podem acessar o portal."""
        self.client.login(username="normal", password="testpass123")
        response = self.client.get(reverse("super_admin:portal"))
        self.assertEqual(response.status_code, 403)

    def test_portal_super_user_acesso(self):
        """Super user pode acessar o portal."""
        self.client.login(username="superadmin", password="testpass123")
        response = self.client.get(reverse("super_admin:portal"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Super Admin Portal")

    def test_portal_lista_tenants(self):
        """Portal mostra tenants cadastrados."""
        self.client.login(username="superadmin", password="testpass123")
        response = self.client.get(reverse("super_admin:portal"))
        self.assertContains(response, "Empresa Teste")

    def test_tenant_criar(self):
        """Super user pode criar tenant com administrador principal."""
        self.client.login(username="superadmin", password="testpass123")
        response = self.client.post(
            reverse("super_admin:tenant_criar"),
            {
                "name": "Nova Empresa",
                "username": "dono_empresa",
                "email": "dono@novaempresa.com",
                "password": "senha12345",
                "password2": "senha12345",
                "nome_completo": "Dono Nova Empresa",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Tenant.objects.filter(name="Nova Empresa").exists())
        self.assertTrue(User.objects.filter(username="dono_empresa").exists())

    def test_tenant_criar_cria_usuario_principal_do_tenant(self):
        """Ao criar tenant, cria também o usuário principal com acesso do tenant."""
        self.client.login(username="superadmin", password="testpass123")
        response = self.client.post(
            reverse("super_admin:tenant_criar"),
            {
                "name": "Nova Empresa",
                "username": "dono_nova_empresa",
                "email": "dono@novaempresa.com",
                "password": "senha12345",
                "password2": "senha12345",
                "nome_completo": "Dono Nova Empresa",
            },
        )
        self.assertEqual(response.status_code, 302)
        tenant = Tenant.objects.get(name="Nova Empresa")
        user = User.objects.get(username="dono_nova_empresa")
        self.assertTrue(Department.objects.filter(tenant=tenant).exists())
        self.assertTrue(user.employee.is_tenant_admin)
        self.assertTrue(user.employee.is_department_admin)

    def test_logout_get_does_not_405(self):
        """GET de logout deve sair da sessão sem erro 405."""
        self.client.login(username="superadmin", password="testpass123")
        response = self.client.get(reverse("logout"))
        self.assertEqual(response.status_code, 302)
        self.assertFalse(response.wsgi_request.user.is_authenticated)

    def test_tenant_excluir_com_validacao_de_senha(self):
        """Super user pode excluir um tenant validando a senha atual."""
        self.client.login(username="superadmin", password="testpass123")
        tenant = Tenant.objects.create(name="Empresa para Excluir")
        response = self.client.post(
            reverse("super_admin:tenant_excluir", args=[tenant.id]),
            {"password": "testpass123"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Tenant.objects.filter(pk=tenant.id).exists())

    def test_tenant_resetar_senha_do_admin(self):
        """Super user pode redefinir a senha do administrador principal do tenant."""
        self.client.login(username="superadmin", password="testpass123")
        tenant = Tenant.objects.create(name="Empresa com Admin")
        department = Department.objects.create(tenant=tenant, name="Geral")
        user = User.objects.create_user(
            username="dono_empresa",
            email="dono@empresa.com",
            password="senha-antiga123",
        )
        user.employee = None
        from multi_tenant.models import Employee

        Employee.objects.create(
            user=user,
            department=department,
            is_department_admin=True,
            is_tenant_admin=True,
        )

        response = self.client.post(
            reverse("super_admin:tenant_resetar_senha", args=[tenant.id]),
            {
                "username": "dono_empresa",
                "password": "novaSenha123",
                "password2": "novaSenha123",
            },
        )
        self.assertEqual(response.status_code, 302)
        user.refresh_from_db()
        self.assertTrue(user.check_password("novaSenha123"))
        self.assertTrue(self.client.login(username="dono_empresa", password="novaSenha123"))

    def test_tenant_detalhe(self):
        """Super user pode ver detalhe do tenant."""
        self.client.login(username="superadmin", password="testpass123")
        response = self.client.get(reverse("super_admin:tenant_detalhe", args=[self.tenant.id]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Empresa Teste")

    def test_criar_super_user(self):
        """Super user pode criar outro super user."""
        self.client.login(username="superadmin", password="testpass123")
        response = self.client.post(
            reverse("super_admin:criar_super_user"),
            {
                "username": "novo_super",
                "email": "novo@test.com",
                "password": "senha12345",
                "password2": "senha12345",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(User.objects.filter(username="novo_super", is_superuser=True).exists())

    def test_super_users_lista(self):
        """Super user pode listar super users."""
        self.client.login(username="superadmin", password="testpass123")
        response = self.client.get(reverse("super_admin:super_users"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "superadmin")
