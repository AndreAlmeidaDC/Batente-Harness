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
        """Super user pode criar tenant."""
        self.client.login(username="superadmin", password="testpass123")
        response = self.client.post(
            reverse("super_admin:tenant_criar"),
            {"name": "Nova Empresa"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Tenant.objects.filter(name="Nova Empresa").exists())

    def test_tenant_detalhe(self):
        """Super user pode ver detalhe do tenant."""
        self.client.login(username="superadmin", password="testpass123")
        response = self.client.get(
            reverse("super_admin:tenant_detalhe", args=[self.tenant.id])
        )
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
        self.assertTrue(
            User.objects.filter(username="novo_super", is_superuser=True).exists()
        )

    def test_super_users_lista(self):
        """Super user pode listar super users."""
        self.client.login(username="superadmin", password="testpass123")
        response = self.client.get(reverse("super_admin:super_users"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "superadmin")
