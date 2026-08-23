"""Testes de fluxo da interface no-code (usabilidade básica)."""

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from agente_runtime.models import AgentTemplate, AgentSession
from billing_byok.models import BillingPlan, TenantByokConfig
from multi_tenant.models import Department, Employee, Tenant

SKILL_VALIDO = """---
name: assistente-teste
description: Assistente de teste da interface.
harness:
  blueprint: react_loop
  tools: []
  gates: []
  max_turns: 10
  budget_limit: 5.0
---
# Assistente

Voce responde de forma objetiva.
"""


class InterfaceFlowTestCase(TestCase):
    """Navega as principais rotas autenticadas e o fluxo designer->chat."""

    def setUp(self):
        self.tenant = Tenant.objects.create(name="Empresa Teste", active_plan_status="ACTIVE")
        plano = BillingPlan.objects.create(name="Plano Pro", price_monthly=199.00)
        TenantByokConfig.objects.create(tenant=self.tenant, plan=plano, max_monthly_budget=500)
        self.dep = Department.objects.create(tenant=self.tenant, name="Financeiro")
        user = User.objects.create_user(username="demo", password="admin123")
        self.emp = Employee.objects.create(user=user, department=self.dep)
        self.client.login(username="demo", password="admin123")

    def test_login_e_home_autenticada(self):
        """Login renderiza e a home autenticada exibe o resumo do tenant."""
        self.client.logout()
        resp = self.client.get(reverse("login"))
        self.assertEqual(resp.status_code, 200)

        self.client.login(username="demo", password="admin123")
        resp = self.client.get(reverse("interface_no_code:home"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Empresa Teste")

    def test_designer_cria_e_compila_agente(self):
        """Criar rascunho e compilar SKILL valida e ativa o agente (PRONTO)."""
        resp = self.client.get(reverse("interface_no_code:designer"))
        self.assertEqual(resp.status_code, 200)

        resp = self.client.post(reverse("interface_no_code:criar_agente"), {"nome": "Assistente", "persona_prompt": "oi"}, follow=True)
        self.assertEqual(resp.status_code, 200)
        template = AgentTemplate.objects.get(name="Assistente")
        self.assertEqual(template.life_status, "RASCUNHO")

        resp = self.client.post(
            reverse("interface_no_code:compilar_skill", args=[template.id]),
            {"skill_markdown": SKILL_VALIDO},
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        template.refresh_from_db()
        self.assertEqual(template.life_status, "PRONTO")
        self.assertEqual(template.blueprint, "react_loop")
        self.assertTrue(template.spec_json)

    def test_compilar_skill_invalido_nao_ativa(self):
        """SKILL.md inválido não promove o agente a PRONTO."""
        template = AgentTemplate.objects.create(
            department=self.dep, name="Ruim", life_status="RASCUNHO", created_by=self.emp
        )
        resp = self.client.post(
            reverse("interface_no_code:compilar_skill", args=[template.id]),
            {"skill_markdown": "sem frontmatter"},
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        template.refresh_from_db()
        self.assertEqual(template.life_status, "RASCUNHO")

    def test_chat_inicia_sessao_com_runtime(self):
        """Nova sessão é criada e o runtime executa sem quebrar (FAILED sem chave)."""
        template = AgentTemplate.objects.create(
            department=self.dep,
            name="Assistente",
            life_status="PRONTO",
            created_by=self.emp,
        )
        resp = self.client.post(
            reverse("interface_no_code:nova_sessao"),
            {"agente_id": template.id, "mensagem": "Olá"},
        )
        self.assertEqual(resp.status_code, 302)
        sessao = AgentSession.objects.get(agent_template=template, employee=self.emp)
        self.assertIn(sessao.status, ("COMPLETED", "FAILED"))

        resp = self.client.get(reverse("interface_no_code:chat_agente_sessao", args=[sessao.id]))
        self.assertEqual(resp.status_code, 200)

    def test_inbox_e_relatorio_renderizam(self):
        """Inbox vazio e relatório de sessão renderizam sem erro."""
        resp = self.client.get(reverse("interface_no_code:inbox_aprovacao"))
        self.assertEqual(resp.status_code, 200)

        template = AgentTemplate.objects.create(
            department=self.dep, name="Assistente", life_status="PRONTO", created_by=self.emp
        )
        sessao = AgentSession.objects.create(agent_template=template, employee=self.emp)
        resp = self.client.get(reverse("interface_no_code:relatorio_sessao", args=[sessao.id]))
        self.assertEqual(resp.status_code, 200)