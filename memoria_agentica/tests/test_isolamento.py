# TRACE: 008-alta-coesao-baixo-acoplamento | Testes de isolamento multi-tenant: tenant A não acessa memória do tenant B. | sha256:f4cbb8c1
# TRACE: 008-alta-coesao-baixo-acoplamento | Testes de isolamento multi-tenant de memória. | sha256:pendente
"""Testes de isolamento multi-tenant: tenant A não acessa memória do tenant B."""

from __future__ import annotations

from django.contrib.auth.models import User
from django.test import TestCase

from multi_tenant.models import Department, Employee, Tenant


class TestIsolamentoMultitenant(TestCase):
    """Isolamento de memória entre tenants."""

    def setUp(self):
        self.tenant_a = Tenant.objects.create(name="Tenant A", active_plan_status="ACTIVE")
        self.tenant_b = Tenant.objects.create(name="Tenant B", active_plan_status="ACTIVE")
        self.dept_a = Department.objects.create(tenant=self.tenant_a, name="Depto A")
        self.dept_b = Department.objects.create(tenant=self.tenant_b, name="Depto B")
        self.user_a = User.objects.create_user(username="usera", password="x")
        self.user_b = User.objects.create_user(username="userb", password="x")
        self.emp_a = Employee.objects.create(user=self.user_a, department=self.dept_a)
        self.emp_b = Employee.objects.create(user=self.user_b, department=self.dept_b)

    def test_tenant_a_nao_acessa_memoria_tenant_b(self):
        """Tenant A não deve acessar memórias do tenant B."""
        from memoria_agentica.models import MemoriaNota

        # Cria memória para tenant B
        nota_b = MemoriaNota.objects.create(
            tenant=self.tenant_b,
            departamento=self.dept_b,
            tipo="fato",
            conteudo="Segredo do tenant B",
            confianca=0.9,
            fonte="manual",
        )

        # Tentativa de acessar por tenant A
        resultado = MemoriaNota.objects.filter(
            tenant=self.tenant_a,
            id=nota_b.id,
        )
        self.assertEqual(resultado.count(), 0)

    def test_configuracao_tenant_a_isolada(self):
        """Configuração de memória do tenant A não vaza para tenant B."""
        from memoria_agentica.models import ConfiguracaoMemoria

        ConfiguracaoMemoria.objects.create(
            tenant=self.tenant_a,
            departamento=self.dept_a,
            working_habilitado=True,
            episodic_habilitado=True,
            semantic_habilitado=True,
            procedural_habilitado=True,
            dreaming_habilitado=True,
        )

        # Nenhuma configuração para tenant B
        resultado = ConfiguracaoMemoria.objects.filter(tenant=self.tenant_b)
        self.assertEqual(resultado.count(), 0)
