# TRACE: 008-alta-coesao-baixo-acoplamento | UI de chat por estado da sessão e polling (T161). | sha256:6cd06c7f
"""UI de chat por estado da sessão e polling (T161).

Cada estado precisa renderizar sua própria UI (form, banner, retry) e o
polling precisa cobrir ``RUNNING`` e ``WAITING_FOR_APPROVAL``, recarregando
em qualquer mudança de estado.
"""

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from agente_runtime.models import AgentSession, AgentTemplate
from multi_tenant.models import Department, Employee, Tenant


class EstadosDaSessaoUiTests(TestCase):
    """Template do chat renderiza a UI correta para cada status."""

    def setUp(self):
        self.tenant = Tenant.objects.create(name="Empresa UI", active_plan_status="ACTIVE")
        self.dep = Department.objects.create(tenant=self.tenant, name="Ops")
        user = User.objects.create_user(username="demo", password="admin123")
        self.emp = Employee.objects.create(user=user, department=self.dep)
        self.client.login(username="demo", password="admin123")
        self.template = AgentTemplate.objects.create(
            department=self.dep, name="Assistente", life_status="PRONTO", created_by=self.emp
        )

    def _pagina(self, status, state_data=None, finished=True):
        sessao = AgentSession.objects.create(
            agent_template=self.template,
            employee=self.emp,
            status=status,
            state_data=state_data or {},
            finished_at=timezone.now() if finished else None,
        )
        resp = self.client.get(reverse("interface_no_code:chat_agente_sessao", args=[sessao.id]))
        self.assertEqual(resp.status_code, 200)
        return resp

    def test_running_mostra_form_typing_e_processamento(self):
        """RUNNING: formulário, indicador digitando e barra de processamento."""
        resp = self._pagina("RUNNING", finished=False)
        self.assertContains(resp, 'id="chat-form"')
        self.assertContains(resp, 'id="typing-indicator"')
        self.assertContains(resp, 'class="processing-bar"')
        self.assertNotContains(resp, "Tentar Novamente")

    def test_waiting_mostra_banner_sem_form(self):
        """WAITING_FOR_APPROVAL: banner + Inbox, sem formulário de mensagem."""
        resp = self._pagina("WAITING_FOR_APPROVAL", finished=False)
        self.assertContains(resp, "Acao suspensa aguardando aprovacao humana.")
        self.assertContains(resp, "Ir para Inbox")
        self.assertNotContains(resp, 'id="chat-form"')
        self.assertContains(resp, "sessionStatus === 'WAITING_FOR_APPROVAL'")

    def test_completed_mostra_form_de_continuacao_e_relatorio(self):
        """COMPLETED: formulário de continuação (T160) + relatório final."""
        resp = self._pagina("COMPLETED")
        self.assertContains(resp, 'id="chat-form"')
        self.assertContains(resp, "Ver Relatorio Final da Sessao")
        self.assertNotContains(resp, "Tentar Novamente")

    def test_failed_mostra_retry_erro_e_sem_form(self):
        """FAILED: painel de erro com causa, retry e sem formulário."""
        resp = self._pagina("FAILED", state_data={"aprovacao": {"erro": "chave nao encontrada"}})
        self.assertContains(resp, "O agente encontrou um problema.")
        self.assertContains(resp, "chave nao encontrada")
        self.assertContains(resp, "Tentar Novamente")
        self.assertNotContains(resp, 'id="chat-form"')

    def test_failed_sem_detalhe_mostra_aviso_generico(self):
        """Sem causa registrada, o painel oferece o relatório (fallback)."""
        resp = self._pagina("FAILED")
        self.assertContains(resp, "Falha sem motivo detalhado registrado")
        self.assertContains(resp, "Abra o relatório para ver a trilha e os logs")

    def test_polling_recarrega_em_mudanca_de_estado_e_no_limite(self):
        """Polling cobre ambos estados ativos e recarrega em transição/limite."""
        for status in ("RUNNING", "WAITING_FOR_APPROVAL"):
            with self.subTest(status=status):
                resp = self._pagina(status, finished=False)
                self.assertContains(resp, "data.status !== statusAtual")
                self.assertContains(resp, "pollCount > maxPolls")
                self.assertContains(resp, "window.location.reload()")

    def test_completed_nao_entra_em_execucao(self):
        """Sessão terminal não entra em polling (estado final estático)."""
        resp = self._pagina("COMPLETED")
        self.assertContains(resp, "var sessionStatus = 'COMPLETED';")
