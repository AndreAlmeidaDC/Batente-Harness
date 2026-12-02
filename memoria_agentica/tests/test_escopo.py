# TRACE: 008-alta-coesao-baixo-acoplamento | Testes de constraint de exatamente um escopo em ConfiguracaoMemoria. | sha256:bf2a25cc
# TRACE: 008-alta-coesao-baixo-acoplamento | Testes de constraint de escopo de ConfiguracaoMemoria. | sha256:pendente
"""Testes de constraint de exatamente um escopo em ConfiguracaoMemoria."""

from __future__ import annotations

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.test import TestCase

from multi_tenant.models import Department, Tenant


class TestConfiguracaoMemoriaEscopo(TestCase):
    """Constraint de exatamente um escopo preenchido."""

    def setUp(self):
        self.tenant = Tenant.objects.create(name="Tenant Teste", active_plan_status="ACTIVE")
        self.dept = Department.objects.create(tenant=self.tenant, name="Depto")
        self.user = User.objects.create_user(username="user_t", password="x")

    def test_apenas_tenant_preenchido(self):
        """Apenas tenant preenchido é válido."""
        from memoria_agentica.models import ConfiguracaoMemoria

        cfg = ConfiguracaoMemoria(
            tenant=self.tenant,
            working_habilitado=True,
            episodic_habilitado=True,
            semantic_habilitado=True,
            procedural_habilitado=True,
        )
        cfg.clean()  # Não deve levantar exceção
        cfg.save()
        self.assertIsNotNone(cfg.pk)

    def test_apenas_departamento_preenchido(self):
        """Apenas department preenchido é válido."""
        from memoria_agentica.models import ConfiguracaoMemoria

        cfg = ConfiguracaoMemoria(
            department=self.dept,
            working_habilitado=True,
            episodic_habilitado=True,
            semantic_habilitado=True,
            procedural_habilitado=True,
        )
        cfg.clean()
        cfg.save()
        self.assertIsNotNone(cfg.pk)

    def test_multiplos_escopos_rejeitados(self):
        """Mais de um escopo preenchido deve ser rejeitado."""
        from memoria_agentica.models import ConfiguracaoMemoria

        cfg = ConfiguracaoMemoria(
            tenant=self.tenant,
            department=self.dept,
            working_habilitado=True,
            episodic_habilitado=True,
            semantic_habilitado=True,
            procedural_habilitado=True,
        )
        with self.assertRaises(ValidationError):
            cfg.clean()

    def test_nenhum_escopo_rejeitado(self):
        """Nenhum escopo preenchido deve ser rejeitado."""
        from memoria_agentica.models import ConfiguracaoMemoria

        cfg = ConfiguracaoMemoria(
            working_habilitado=True,
            episodic_habilitado=True,
            semantic_habilitado=True,
            procedural_habilitado=True,
        )
        with self.assertRaises(ValidationError):
            cfg.clean()
