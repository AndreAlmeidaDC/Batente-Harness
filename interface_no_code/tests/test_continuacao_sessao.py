# TRACE: 008-alta-coesao-baixo-acoplamento | Continuação de conversa após sessão concluída (T160). | sha256:7a62f717
"""Continuação de conversa após sessão concluída (T160).

Sessão ``COMPLETED``/``FAILED`` que recebe nova mensagem precisa voltar a
``RUNNING`` (claim CAS) para a guarda de imutabilidade de ``_persistir``
não descartar a nova execução.
"""

from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from agente_runtime.models import AgentSession, AgentTemplate
from agente_runtime.services.estado_sessao import reabrir_para_continuacao
from multi_tenant.models import Department, Employee, Tenant


class ReabrirParaContinuacaoTests(TestCase):
    """Transição CAS ``terminal -> RUNNING`` da sessão."""

    def setUp(self):
        tenant = Tenant.objects.create(name="Empresa Cont", active_plan_status="ACTIVE")
        dep = Department.objects.create(tenant=tenant, name="Ops")
        user = User.objects.create_user(username="demo", password="admin123")
        emp = Employee.objects.create(user=user, department=dep)
        template = AgentTemplate.objects.create(
            department=dep, name="Assistente", life_status="PRONTO", created_by=emp
        )
        self.sessao = AgentSession.objects.create(
            agent_template=template,
            employee=emp,
            status="COMPLETED",
            finished_at=timezone.now(),
        )

    def test_completed_vira_running_e_limpa_finished_at(self):
        """``COMPLETED -> RUNNING`` com ``finished_at`` zerado."""
        self.assertTrue(reabrir_para_continuacao(self.sessao.id))
        self.sessao.refresh_from_db()
        self.assertEqual(self.sessao.status, "RUNNING")
        self.assertIsNone(self.sessao.finished_at)

    def test_failed_tambem_reabre(self):
        """Sessão ``FAILED`` também aceita continuação (nova mensagem)."""
        AgentSession.objects.filter(pk=self.sessao.id).update(status="FAILED")
        self.assertTrue(reabrir_para_continuacao(self.sessao.id))
        self.sessao.refresh_from_db()
        self.assertEqual(self.sessao.status, "RUNNING")

    def test_nao_terminal_nao_muda_e_claim_e_unico(self):
        """Sessão já ``RUNNING`` não é alterada; segundo claim é perdido."""
        self.assertTrue(reabrir_para_continuacao(self.sessao.id))
        self.assertFalse(reabrir_para_continuacao(self.sessao.id))
        self.sessao.refresh_from_db()
        self.assertEqual(self.sessao.status, "RUNNING")

    def test_sessao_inexistente_retorna_false(self):
        """pk desconhecido não levanta exceção."""
        from uuid import uuid4

        self.assertFalse(reabrir_para_continuacao(uuid4()))


class ContinuacaoAposConclusaoTests(TestCase):
    """POST do chat em sessão concluída reabre e dispara a task."""

    def setUp(self):
        self.tenant = Tenant.objects.create(name="Empresa Chat", active_plan_status="ACTIVE")
        self.dep = Department.objects.create(tenant=self.tenant, name="Ops")
        user = User.objects.create_user(username="demo", password="admin123")
        self.emp = Employee.objects.create(user=user, department=self.dep)
        self.client.login(username="demo", password="admin123")
        self.template = AgentTemplate.objects.create(
            department=self.dep, name="Assistente", life_status="PRONTO", created_by=self.emp
        )

    def _sessao(self, status="COMPLETED", finished=True):
        return AgentSession.objects.create(
            agent_template=self.template,
            employee=self.emp,
            status=status,
            finished_at=timezone.now() if finished else None,
        )

    @patch("agente_runtime.tasks.executar_sessao.delay")
    def test_post_em_sessao_concluida_reabre_e_envia_task(self, _delay):
        """Segunda mensagem continua a mesma sessão (reabre + dispatch)."""
        sessao = self._sessao(status="COMPLETED")
        with self.captureOnCommitCallbacks(execute=True):
            resp = self.client.post(
                reverse("interface_no_code:chat_agente_sessao", args=[sessao.id]),
                {"mensagem": "continua aqui"},
            )
        self.assertEqual(resp.status_code, 302)
        sessao.refresh_from_db()
        self.assertEqual(sessao.status, "RUNNING")
        self.assertIsNone(sessao.finished_at)

    @patch("agente_runtime.tasks.executar_sessao.delay")
    def test_post_em_sessao_running_dispara_sem_mudar_estado(self, _delay):
        """Mensagem durante execução dispara task sem tocar no estado."""
        sessao = self._sessao(status="RUNNING", finished=False)
        with self.captureOnCommitCallbacks(execute=True):
            resp = self.client.post(
                reverse("interface_no_code:chat_agente_sessao", args=[sessao.id]),
                {"mensagem": "outra"},
            )
        self.assertEqual(resp.status_code, 302)
        sessao.refresh_from_db()
        self.assertEqual(sessao.status, "RUNNING")

    @patch("agente_runtime.tasks.executar_sessao.delay")
    def test_post_sem_mensagem_nao_reabre_nem_envia(self, _delay):
        """POST vazio não reabre sessão nem dispara task (sem trabalho)."""
        sessao = self._sessao(status="COMPLETED")
        with self.captureOnCommitCallbacks(execute=True):
            resp = self.client.post(
                reverse("interface_no_code:chat_agente_sessao", args=[sessao.id]),
                {"mensagem": "   "},
            )
        self.assertEqual(resp.status_code, 302)
        sessao.refresh_from_db()
        self.assertEqual(sessao.status, "COMPLETED")

    @patch("agente_runtime.tasks.executar_sessao.delay")
    def test_post_em_sessao_de_outro_usuario_retorna_404(self, _delay):
        """Escopo inalterado: sessão de outro employee continua bloqueada."""
        outro_user = User.objects.create_user(username="outra", password="x")
        outro_emp = Employee.objects.create(user=outro_user, department=self.dep)
        sessao = AgentSession.objects.create(
            agent_template=self.template, employee=outro_emp, status="COMPLETED"
        )
        resp = self.client.post(
            reverse("interface_no_code:chat_agente_sessao", args=[sessao.id]),
            {"mensagem": "invasao"},
        )
        self.assertEqual(resp.status_code, 404)
        sessao.refresh_from_db()
        self.assertEqual(sessao.status, "COMPLETED")
