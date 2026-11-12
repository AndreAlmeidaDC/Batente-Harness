# TRACE: 008-alta-coesao-baixo-acoplamento | Testes das views do Gêmeo Digital (Equipe Organograma) e HTMX. | sha256:7d8a44db
"""Testes das views do Gêmeo Digital (Equipe Organograma) e HTMX."""

import pytest
from django.contrib.auth.models import User
from django.urls import reverse

from agente_runtime.models import AgentSession, AgentTemplate
from multi_tenant.models import Department, Employee, Tenant
from rag.models import RagDocumento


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

    def test_mover_agente_transfere_rag_do_departamento_e_limpa_rag_do_agente(
        self, client, employee_admin
    ):
        """Ao mover, o documento do departamento acompanha o alvo e os documentos do agente são removidos."""
        client.force_login(employee_admin.user)
        dept_origem = employee_admin.department
        dept_destino = Department.objects.create(
            tenant=employee_admin.department.tenant, name="Vendas"
        )
        agente = AgentTemplate.objects.create(
            department=dept_origem,
            name="Analista de suporte",
            created_by=employee_admin,
            life_status="ATIVO",
        )

        doc_departamento = RagDocumento.objects.create(
            tenant=employee_admin.department.tenant,
            department=dept_origem,
            escopo="departamento",
            document_name="Manual de atendimento",
            status="INDEXED",
        )
        doc_agente = RagDocumento.objects.create(
            tenant=employee_admin.department.tenant,
            department=dept_origem,
            agent_template=agente,
            escopo="agente",
            document_name="Contexto pessoal do agente",
            status="INDEXED",
        )

        response = client.post(
            reverse("interface_no_code:mover_agente"),
            {"agente_id": str(agente.id), "department_id": str(dept_destino.id)},
            follow=True,
        )

        agente.refresh_from_db()
        assert agente.department_id == dept_destino.id
        doc_departamento.refresh_from_db()
        assert doc_departamento.department_id == dept_destino.id
        assert not RagDocumento.objects.filter(pk=doc_agente.pk).exists()
        assert response.status_code == 200
        assert "movido" in response.content.decode().lower()
