# TRACE: 008-alta-coesao-baixo-acoplamento | Testes TDD para o Wizard de Contratação da Equipe Digital (PME). | sha256:76d875d5
"""Testes TDD para o Wizard de Contratação da Equipe Digital (PME)."""

import pytest
from django.contrib.auth.models import User
from django.urls import reverse

from agente_runtime.models import AgentTemplate
from multi_tenant.models import Department, Employee, Tenant


@pytest.mark.django_db
class TestWizardEquipe:
    @pytest.fixture
    def tenant(self):
        return Tenant.objects.create(name="Tenant Teste")

    @pytest.fixture
    def employee(self, tenant):
        dept = Department.objects.create(tenant=tenant, name="Vendas")
        user = User.objects.create_user(username="dono")
        return Employee.objects.create(
            user=user,
            department=dept,
            is_department_admin=True,
            is_tenant_admin=True,
        )

    @pytest.fixture
    def gestor(self, employee):
        dept = employee.department
        agente = AgentTemplate.objects.create(
            department=dept,
            name="Gestor de Vendas",
            role="Supervisor",
            created_by=employee,
            life_status="ATIVO",
        )
        dept.supervisor_agent = agente
        dept.save()
        return agente

    def test_wizard_contratacao_criar_operador_com_kit_harness(self, client, employee, gestor):
        """
        Ao contratar um operador, ele DEVE obrigatoriamente herdar o Kit Harness:
        - LLM-as-Judge na tool_allowlist
        - Auditoria (LGPD) e Observabilidade em spec_json
        """
        client.force_login(employee.user)

        # Simulando payload simples PME, sem hiperparametros expostos
        payload = {
            "nome": "Assistente Vendedor",
            "cargo": "Atendimento Frontend",
            "department_id": str(employee.department.id),
            "objetivos": "Atender clientes via chat e vender.",
            "ferramentas_trabalho": ["tool_crm", "tool_email"],  # Simplificacao de MCP/REST
            "camadas_memoria": ["base_vendas"],
        }

        url = reverse("interface_no_code:equipe_contratar")
        response = client.post(url, payload)

        # Deve redirecionar para a visualizacao do organograma
        assert response.status_code == 302
        assert response.url == reverse("interface_no_code:equipe_organograma")

        novo_agente = AgentTemplate.objects.get(name="Assistente Vendedor")

        # Verifica se o Kit Harness foi injetado (Requisitos 7.10 e 7.11)
        assert "verificacao_execucao" in novo_agente.tool_allowlist, (
            "Kit Harness: falta verificacao pos-tool"
        )
        assert "llm_as_judge" in novo_agente.tool_allowlist, "Kit Harness: falta validador de saida"

        # Verifica Observabilidade/LGPD (Auditoria)
        assert novo_agente.spec_json.get("auditoria_lgpd", False) is True
        assert novo_agente.spec_json.get("observabilidade_metrics", False) is True

    def test_wizard_contratacao_alocar_biblioteca_empresa(self, client, employee):
        """
        Deve ser possivel puxar um agente rascunho existente e 'ativa-lo'
        direto na equipe (Alocacao via Biblioteca da Empresa).
        """
        client.force_login(employee.user)

        # Agente na geladeira (rascunho, sem estar na arvore ativa)
        agente_existente = AgentTemplate.objects.create(
            department=employee.department,
            name="Especialista Pricing",
            role="Precificador",
            created_by=employee,
            life_status="RASCUNHO",
        )

        payload = {
            "acao": "importar_biblioteca",
            "agent_template_id": str(agente_existente.id),
            "department_id": str(employee.department.id),
        }

        url = reverse("interface_no_code:equipe_contratar")
        client.post(url, payload)

        agente_existente.refresh_from_db()
        assert agente_existente.life_status == "ATIVO"
        # Garante que o kit harness tambem foi atualizado ao ativar
        assert "verificacao_execucao" in agente_existente.tool_allowlist
