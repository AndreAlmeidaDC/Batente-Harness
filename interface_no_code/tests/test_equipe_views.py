"""Testes das views do Gêmeo Digital (Equipe Organograma) e HTMX."""

import pytest
from django.contrib.auth.models import User
from django.urls import reverse

from agente_runtime.models import AgentSession, AgentTemplate
from multi_tenant.models import Department, Employee, Tenant


@pytest.mark.django_db
class TestEquipeViews:
    @pytest.fixture
    def tenant(self):
        return Tenant.objects.create(name="Empresa Teste")

    @pytest.fixture
    def employee_admin(self, tenant):
        dept = Department.objects.create(tenant=tenant, name="TI")
        user = User.objects.create_user(username="admin_equipe")
        emp = Employee.objects.create(
            user=user, department=dept, is_tenant_admin=True, is_department_admin=True
        )
        return emp

    def test_view_equipe_retorna_html_arvore(self, client, employee_admin):
        """GET /equipe/ deve renderizar o template da árvore com 200."""
        client.force_login(employee_admin.user)
        url = reverse("interface_no_code:equipe_organograma")
        response = client.get(url)
        assert response.status_code == 200
        assert "Gêmeo Digital" in response.content.decode()

    def test_htmx_status_execucao_agente_running(self, client, employee_admin):
        """Se há AgentSession RUNNING, o endpoint retorna o ID do agente."""
        client.force_login(employee_admin.user)

        agente = AgentTemplate.objects.create(
            department=employee_admin.department,
            name="Assistente Teste",
            created_by=employee_admin,
            life_status="ATIVO",
        )
        sessao = AgentSession.objects.create(
            agent_template=agente,
            employee=employee_admin,
            status="RUNNING",
        )

        url = reverse("interface_no_code:equipe_status_execucao")
        response = client.get(url)
        assert response.status_code == 200
        assert str(agente.id) in response.content.decode()

    def test_htmx_status_execucao_sem_sessoes_ativas(self, client, employee_admin):
        """Se não há AgentSession RUNNING, retorna lista vazia."""
        client.force_login(employee_admin.user)
        url = reverse("interface_no_code:equipe_status_execucao")
        response = client.get(url)
        assert response.status_code == 200
        assert "[]" in response.content.decode()
