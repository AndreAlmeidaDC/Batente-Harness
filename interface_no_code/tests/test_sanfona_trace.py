# TRACE: 008-alta-coesao-baixo-acoplamento | Sanfona de trace por mensagem no chat (T165). | sha256:c5e2da33
"""Sanfona de trace por mensagem no chat (T165).

Cada resposta exibe o trace da própria execução; mensagens antigas sem
trace não reutilizam o ``live_status`` da última execução.
"""

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from agente_runtime.models import AgentSession, AgentTemplate
from multi_tenant.models import Department, Employee, Tenant


class SanfonaTraceTests(TestCase):
    """Template renderiza o accordion a partir de ``msg.trace``."""

    def setUp(self):
        tenant = Tenant.objects.create(name="Empresa Trace", active_plan_status="ACTIVE")
        dep = Department.objects.create(tenant=tenant, name="Ops")
        user = User.objects.create_user(username="demo", password="admin123")
        emp = Employee.objects.create(user=user, department=dep)
        self.client.login(username="demo", password="admin123")
        self.template = AgentTemplate.objects.create(
            department=dep, name="Assistente", life_status="PRONTO", created_by=emp
        )
        self.emp = emp

    def _pagina(self, messages, live_status=None):
        state_data = {"messages": messages}
        if live_status is not None:
            state_data["live_status"] = live_status
        sessao = AgentSession.objects.create(
            agent_template=self.template,
            employee=self.emp,
            status="COMPLETED",
            state_data=state_data,
            finished_at=timezone.now(),
        )
        resp = self.client.get(reverse("interface_no_code:chat_agente_sessao", args=[sessao.id]))
        self.assertEqual(resp.status_code, 200)
        return resp

    def test_resposta_com_proprio_trace_renderiza_sanfona(self):
        """Mensagem com trace exibe accordion com os steps daquela execução."""
        resp = self._pagina(
            [
                {"role": "user", "content": "pergunta"},
                {
                    "role": "assistant",
                    "content": "resposta",
                    "trace": {
                        "phase": "done",
                        "steps": [{"type": "llm", "content": "step da resposta"}],
                    },
                },
            ]
        )
        self.assertContains(resp, 'class="agent-trace"', count=1)
        self.assertContains(resp, "step da resposta")

    def test_resposta_antiga_nao_reusa_live_status_da_ultima_execucao(self):
        """Sem trace na mensagem, o live_status da execução atual não vaza."""
        resp = self._pagina(
            [
                {"role": "user", "content": "pergunta"},
                {"role": "assistant", "content": "resposta antiga"},
            ],
            live_status={
                "phase": "done",
                "steps": [{"type": "llm", "content": "step da ultima execucao"}],
            },
        )
        self.assertNotContains(resp, 'class="agent-trace"')
        self.assertNotContains(resp, "step da ultima execucao")

    def test_cada_resposta_tem_seu_proprio_trace(self):
        """Duas respostas → dois accordions, cada um com o seu step."""
        resp = self._pagina(
            [
                {"role": "user", "content": "pergunta um"},
                {
                    "role": "assistant",
                    "content": "resposta um",
                    "trace": {"phase": "done", "steps": [{"type": "llm", "content": "trace um"}]},
                },
                {"role": "user", "content": "pergunta dois"},
                {
                    "role": "assistant",
                    "content": "resposta dois",
                    "trace": {
                        "phase": "done",
                        "steps": [{"type": "tool", "content": "trace dois"}],
                    },
                },
            ]
        )
        self.assertContains(resp, 'class="agent-trace"', count=2)
        self.assertContains(resp, "trace um")
        self.assertContains(resp, "trace dois")
