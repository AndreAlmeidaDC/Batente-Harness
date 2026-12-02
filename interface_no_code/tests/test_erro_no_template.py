# TRACE: 008-alta-coesao-baixo-acoplamento | Exibição do erro real e sanitizado no template de chat (T164). | sha256:54a0c3ee
"""Exibição do erro real e sanitizado no template de chat (T164).

O painel de ``FAILED`` mostra a causa registrada (``terminal_motivo`` do
T126, senão o erro de aprovação) — o contexto ``state_data`` precisa chegar
ao template; conteúdo é escapado pelo autoescape e truncado.
"""

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from agente_runtime.models import AgentSession, AgentTemplate
from multi_tenant.models import Department, Employee, Tenant


class ErroRealNoTemplateTests(TestCase):
    """Painel de falha exibe a causa real, na ordem correta e escapada."""

    def setUp(self):
        tenant = Tenant.objects.create(name="Empresa Erro", active_plan_status="ACTIVE")
        dep = Department.objects.create(tenant=tenant, name="Ops")
        user = User.objects.create_user(username="demo", password="admin123")
        emp = Employee.objects.create(user=user, department=dep)
        self.client.login(username="demo", password="admin123")
        self.template = AgentTemplate.objects.create(
            department=dep, name="Assistente", life_status="PRONTO", created_by=emp
        )
        self.emp = emp

    def _pagina(self, state_data):
        sessao = AgentSession.objects.create(
            agent_template=self.template,
            employee=self.emp,
            status="FAILED",
            state_data=state_data,
            finished_at=timezone.now(),
        )
        resp = self.client.get(reverse("interface_no_code:chat_agente_sessao", args=[sessao.id]))
        self.assertEqual(resp.status_code, 200)
        return resp

    def test_terminal_motivo_aparece_no_painel(self):
        """Causa real gravada pelo T126 é exibida no painel de falha."""
        resp = self._pagina({"terminal_motivo": "máximo de turnos atingido"})
        self.assertContains(resp, "máximo de turnos atingido")
        self.assertNotContains(resp, "Detalhes nao disponiveis")

    def test_terminal_motivo_tem_prioridade_sobre_aprovacao(self):
        """A causa da task prevalece sobre o erro legado de aprovação."""
        resp = self._pagina(
            {
                "terminal_motivo": "orcamento excedido: 10 > 5",
                "aprovacao": {"erro": "erro antigo de aprovacao"},
            }
        )
        self.assertContains(resp, "orcamento excedido: 10 &gt; 5")
        self.assertNotContains(resp, "erro antigo de aprovacao")

    def test_erro_de_aprovacao_aparece_sem_motivo(self):
        """Sem motivo terminal, o erro de aprovação (contexto antes ausente)."""
        resp = self._pagina({"aprovacao": {"erro": "chave nao encontrada"}})
        self.assertContains(resp, "chave nao encontrada")

    def test_sem_causa_mostra_fallback(self):
        """Nada registrado → mensagem genérica com ponte para o relatório."""
        resp = self._pagina({})
        self.assertContains(resp, "Falha sem motivo detalhado registrado")
        self.assertContains(resp, "Abra o relat\xf3rio")

    def test_causa_e_escapada(self):
        """Causa com HTML vira texto (autoescape) — não executa script."""
        resp = self._pagina({"terminal_motivo": "<script>alert(1)</script>"})
        self.assertContains(resp, "&lt;script&gt;alert(1)&lt;/script&gt;")
        self.assertNotContains(resp, "<script>alert(1)</script>")
