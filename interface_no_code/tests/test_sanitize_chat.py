# TRACE: 008-alta-coesao-baixo-acoplamento | Sanitização Markdown/HTML do chat (T163). | sha256:c3b92e0b
"""Sanitização Markdown/HTML do chat (T163).

Resposta de LLM e conteúdo do usuário não podem executar script: todo
HTML gerado passa por ``DOMPurify``, o renderer de code escapa a saída e
o preview de anexo usa ``textContent``.
"""

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from agente_runtime.models import AgentSession, AgentTemplate
from multi_tenant.models import Department, Employee, Tenant


class SanitizacaoChatTests(TestCase):
    """Pipeline de renderização do chat é a prova contra payload malicioso."""

    def setUp(self):
        tenant = Tenant.objects.create(name="Empresa XSS", active_plan_status="ACTIVE")
        dep = Department.objects.create(tenant=tenant, name="Ops")
        user = User.objects.create_user(username="demo", password="admin123", is_staff=True)
        emp = Employee.objects.create(user=user, department=dep, is_tenant_admin=True)
        self.client.login(username="demo", password="admin123")
        template = AgentTemplate.objects.create(
            department=dep, name="Assistente", life_status="PRONTO", created_by=emp
        )
        sessao = AgentSession.objects.create(
            agent_template=template, employee=emp, status="COMPLETED"
        )
        self.resp = self.client.get(
            reverse("interface_no_code:chat_agente_sessao", args=[sessao.id])
        )
        self.assertEqual(self.resp.status_code, 200)

    def test_dom_purify_carregado_e_exigido_no_render(self):
        """DOMPurify é carregado e o innerHTML só acontece passando por ele."""
        self.assertContains(self.resp, "dompurify")
        self.assertContains(
            self.resp, "typeof marked !== 'undefined' && typeof DOMPurify !== 'undefined'"
        )
        self.assertContains(
            self.resp,
            "el.innerHTML = DOMPurify.sanitize(typeof html === 'string' ? html : String(html))",
        )

    def test_renderer_de_code_escapa_html_bruto(self):
        """Blocos de código escapam ``<``/``>`` antes de virar HTML."""
        self.assertContains(self.resp, "function escapeHtmlChat(text)")
        # O renderer passa o código pelo escapeHtmlChat antes de injetar no DOM.
        self.assertContains(self.resp, "escapeHtmlChat(code)")

    def test_preview_de_anexo_nao_usa_innerhtml_com_nome(self):
        """Nome de arquivo vai por ``textContent``/nó de texto (sem HTML)."""
        self.assertNotContains(self.resp, "chip.innerHTML")
        self.assertContains(self.resp, "document.createTextNode(this.files[i].name)")

    def test_conteudo_renderizado_via_text_content_origem(self):
        """Markdown lê o texto escapado do DOM como origem (não innerHTML)."""
        self.assertContains(self.resp, "el.textContent || el.innerText")

    def test_wizard_escapa_nome_de_documento_no_innerhtml(self):
        """Wizard de upload escapa nome/id/chunks antes do innerHTML.

        Cobre o template REALMENTE renderizado (`agent_designer/`): havia uma
        cópia morta em `interface_no_code/designer/` que mascarava o defeito
        (T163 validado na fase 7).
        """
        resp = self.client.get(reverse("interface_no_code:criar_agente_wizard"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "function escapeHtml(text)")
        self.assertContains(resp, "escapeHtml(doc.document_name)")
        self.assertContains(resp, "escapeHtml(doc.id)")
        self.assertNotContains(resp, "' + doc.document_name + '")
        self.assertNotContains(resp, "' + doc.id + '")
