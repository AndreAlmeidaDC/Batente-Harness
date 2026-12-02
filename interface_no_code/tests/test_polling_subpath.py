# TRACE: 008-alta-coesao-baixo-acoplamento | Polling do chat relativo ao path da instalação (T162). | sha256:59e33cbf
"""Polling do chat relativo ao path da instalação (T162).

A URL do AJAX vem de ``{% url %}`` (respeita ``FORCE_SCRIPT_NAME``/subpath)
em vez de caminho absoluto hardcoded.
"""

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from agente_runtime.models import AgentSession, AgentTemplate
from multi_tenant.models import Department, Employee, Tenant


class PollingRelativoTests(TestCase):
    """Polling usa a URL reversa em vez de path absoluto."""

    def setUp(self):
        tenant = Tenant.objects.create(name="Empresa Path", active_plan_status="ACTIVE")
        dep = Department.objects.create(tenant=tenant, name="Ops")
        user = User.objects.create_user(username="demo", password="admin123")
        emp = Employee.objects.create(user=user, department=dep)
        self.client.login(username="demo", password="admin123")
        template = AgentTemplate.objects.create(
            department=dep, name="Assistente", life_status="PRONTO", created_by=emp
        )
        self.sessao = AgentSession.objects.create(
            agent_template=template, employee=emp, status="RUNNING"
        )

    def test_polling_usa_url_reversa(self):
        """chatAjaxUrl recebe a URL reversa do endpoint ajax da sessão."""
        resp = self.client.get(
            reverse("interface_no_code:chat_agente_sessao", args=[self.sessao.id])
        )
        self.assertEqual(resp.status_code, 200)
        esperada = reverse("interface_no_code:chat_status_ajax", args=[self.sessao.id])
        self.assertContains(resp, f'var chatAjaxUrl = "{esperada}"')
        self.assertNotContains(resp, "fetch('/chat/'")

    def test_pagina_sem_sessao_define_url_nula(self):
        """Sem sessão ativa, chatAjaxUrl é null (não reverte uuid vazio)."""
        resp = self.client.get(reverse("interface_no_code:chat_agente"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "var chatAjaxUrl = null;")
