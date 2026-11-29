# TRACE: 008-alta-coesao-baixo-acoplamento | Testes para o serviço de montagem do organograma PME. | sha256:47fb1c34
"""Testes para o serviço de montagem do organograma PME."""

import pytest
from django.contrib.auth.models import User

from agente_runtime.models import AgentTemplate
from interface_no_code.services.organograma_service import gerar_arvore_equipe
from multi_tenant.models import Department, Employee, Tenant


@pytest.mark.django_db
class TestOrganogramaService:
    @pytest.fixture
    def tenant(self):
        return Tenant.objects.create(name="Tenant Teste")

    @pytest.fixture
    def tenant_vizinho(self):
        return Tenant.objects.create(name="Outro Tenant")

    @pytest.fixture
    def employee(self, tenant):
        dept = Department.objects.create(tenant=tenant, name="Dept Padrao")
        user = User.objects.create_user(username="func1")
        return Employee.objects.create(user=user, department=dept)

    def test_gerar_arvore_vazia(self, tenant):
        """Todo tenant nasce com o departamento 'Geral' criado pelo signal."""
        arvore = gerar_arvore_equipe(str(tenant.id))
        assert arvore["tenant"] == "Tenant Teste"
        assert len(arvore["departamentos"]) == 1
        assert arvore["departamentos"][0]["nome"] == "Geral"

    def test_gerar_arvore_hierarquia_correta(self, tenant, employee):
        """O supervisor agent deve ir pro no gestor, os demais pra operadores."""
        dept = employee.department

        gestor = AgentTemplate.objects.create(
            department=dept, name="Gestor RH", created_by=employee, life_status="ATIVO"
        )
        operador1 = AgentTemplate.objects.create(
            department=dept, name="Recrutador", created_by=employee, life_status="ATIVO"
        )
        operador2 = AgentTemplate.objects.create(
            department=dept, name="Analista Ponto", created_by=employee, life_status="RASCUNHO"
        )

        dept.supervisor_agent = gestor
        dept.save()

        arvore = gerar_arvore_equipe(str(tenant.id))
        assert len(arvore["departamentos"]) == 2
        # Encontra o Dept Padrao criado pelo teste (além do Geral do signal)
        d = next(d for d in arvore["departamentos"] if d["nome"] == "Dept Padrao")

        assert d["id"] == str(dept.id)
        assert d["nome"] == "Dept Padrao"
        assert d["gestor"]["id"] == str(gestor.id)
        assert d["gestor"]["nome"] == "Gestor RH"
        assert d["gestor"]["id"] == str(gestor.id)
        assert d["gestor"]["nome"] == "Gestor RH"

        operadores_ids = [op["id"] for op in d["operadores"]]
        assert str(operador1.id) in operadores_ids
        assert str(operador2.id) in operadores_ids
        assert str(gestor.id) not in operadores_ids

    def test_gerar_arvore_isolamento_tenant(self, tenant, tenant_vizinho, employee):
        """Garante que tenant nao ve a estrutura do outro."""
        # Cria estrutura no tenant vizinho
        dept_vizinho = Department.objects.create(tenant=tenant_vizinho, name="Vendas Vizinho")
        AgentTemplate.objects.create(department=dept_vizinho, name="Espiao", created_by=employee)

        # Arvore do tenant teste deve ter o Geral (signal) + o Dept Padrao (teste),
        # mas nao o departamento do tenant vizinho (isolamento).
        arvore = gerar_arvore_equipe(str(tenant.id))
        assert len(arvore["departamentos"]) == 2
        nomes = [d["nome"] for d in arvore["departamentos"]]
        assert "Dept Padrao" in nomes
        assert "Vendas Vizinho" not in nomes
        dept_padrao = next(d for d in arvore["departamentos"] if d["nome"] == "Dept Padrao")
        assert dept_padrao["gestor"] is None
        assert len(dept_padrao["operadores"]) == 0
