# TRACE: 008-alta-coesao-baixo-acoplamento | Testes do vinculo Employee <-> GovernanceLevel. | sha256:96c29bfe
"""Testes do vinculo Employee <-> GovernanceLevel.

Verifica que:
- Employee pode ter governance_level (nullable)
- Form renderiza o campo
- View salva corretamente
- GovernanceLevel影响力 permissões do employee
"""

import pytest
from django.contrib.auth.models import User
from django.test import TestCase, Client
from multi_tenant.models import Employee, Department, GovernanceLevel, Tenant


@pytest.fixture
def tenant(db):
    return Tenant.objects.create(name="Empresa Teste")


@pytest.fixture
def department(tenant):
    return Department.objects.create(name="Vendas", tenant=tenant)


@pytest.fixture
def governance_level(tenant):
    return GovernanceLevel.objects.create(
        name="Supervisor",
        tenant=tenant,
        pode_criar_agentes=True,
        pode_ver_auditoria=True,
    )


@pytest.fixture
def user_obj(db):
    return User.objects.create_user(username="teste_user", password="test123", first_name="Teste")


class TestEmployeeGovernanceLevel:
    """T051: Employee deve aceitar governance_level nullable."""

    def test_employee_without_governance_level(self, department, user_obj):
        emp = Employee.objects.create(user=user_obj, department=department)
        assert emp.governance_level is None

    def test_employee_with_governance_level(self, department, user_obj, governance_level):
        emp = Employee.objects.create(
            user=user_obj, department=department, governance_level=governance_level
        )
        emp.refresh_from_db()
        assert emp.governance_level == governance_level

    def test_governance_level_set_null_on_delete(self, department, user_obj, governance_level):
        emp = Employee.objects.create(
            user=user_obj, department=department, governance_level=governance_level
        )
        governance_level.delete()
        emp.refresh_from_db()
        assert emp.governance_level is None

    def test_governance_level_reverse_relation(self, department, user_obj, governance_level):
        emp = Employee.objects.create(
            user=user_obj, department=department, governance_level=governance_level
        )
        assert governance_level.employees.count() == 1
        assert governance_level.employees.first() == emp


class TestUsuarioFormGovernanceLevel:
    """T053: UsuarioForm deve incluir campo governance_level."""

    def test_form_has_governance_level_field(self, tenant):
        from interface_no_code.forms import UsuarioForm

        form = UsuarioForm(tenant=tenant)
        assert "governance_level" in form.fields

    def test_governance_level_queryset_filtered_by_tenant(self, tenant, governance_level):
        from interface_no_code.forms import UsuarioForm

        form = UsuarioForm(tenant=tenant)
        qs = form.fields["governance_level"].queryset
        assert qs.filter(pk=governance_level.pk).exists()

    def test_governance_level_is_optional(self, tenant):
        from interface_no_code.forms import UsuarioForm

        form = UsuarioForm(tenant=tenant)
        assert form.fields["governance_level"].required is False


class TestUsuarioFormExecutar:
    """T053: executar() deve salvar governance_level no Employee."""

    def test_executar_with_governance_level(self, tenant, department, governance_level):
        from interface_no_code.forms import UsuarioForm

        data = {
            "username": "novo_user",
            "nome_completo": "Novo Usuario",
            "email": "novo@teste.com",
            "senha": "senha123",
            "papel": "funcionario",
            "departamento": department.pk,
            "governance_level": governance_level.pk,
        }
        form = UsuarioForm(data, tenant=tenant)
        assert form.is_valid(), form.errors
        user = form.executar()
        emp = Employee.objects.get(user=user)
        assert emp.governance_level == governance_level

    def test_executar_without_governance_level(self, tenant, department):
        from interface_no_code.forms import UsuarioForm

        data = {
            "username": "novo_user2",
            "nome_completo": "Novo Usuario 2",
            "email": "novo2@teste.com",
            "senha": "senha123",
            "papel": "funcionario",
            "departamento": department.pk,
            "governance_level": "",
        }
        form = UsuarioForm(data, tenant=tenant)
        assert form.is_valid(), form.errors
        user = form.executar()
        emp = Employee.objects.get(user=user)
        assert emp.governance_level is None


class TestUsuarioFormView:
    """T054: View usuario_form deve renderizar campo governance_level."""

    def test_view_renders_governance_level(self, tenant, department):
        client = Client()
        user_admin = User.objects.create_user(
            username="admin_test", password="admin123", is_staff=True
        )
        Employee.objects.create(user=user_admin, department=department, is_tenant_admin=True)
        client.force_login(user_admin)
        response = client.get("/governanca/usuarios/novo/")
        assert response.status_code == 200
        assert "governance_level" in response.content.decode()

    def test_view_edit_shows_governance_level(self, tenant, department, governance_level):
        client = Client()
        user_admin = User.objects.create_user(
            username="admin_edit", password="admin123", is_staff=True
        )
        Employee.objects.create(user=user_admin, department=department, is_tenant_admin=True)
        client.force_login(user_admin)
        user_to_edit = User.objects.create_user(username="edit_user", password="edit123")
        emp = Employee.objects.create(
            user=user_to_edit, department=department, governance_level=governance_level
        )
        response = client.get(f"/governanca/usuarios/{emp.pk}/editar/")
        assert response.status_code == 200
        content = response.content.decode()
        assert "governance_level" in content
