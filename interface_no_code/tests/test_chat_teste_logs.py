# TRACE: 008-alta-coesao-baixo-acoplamento | Endpoint de logs do chat-teste com campos reais (T167). | sha256:92be70ab
"""Endpoint de logs do chat-teste com campos reais (T167).

``chat_teste_logs`` consultava ``tool_name``/``tool_input``/``tool_output``
(inexistentes em ``SessionStep``) → ``FieldError`` → 500 em toda chamada;
``created_at`` (datetime) e ``cost``/``custo`` (Decimal) exigem encoder.
"""

from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from agente_runtime.models import (
    AgentSession,
    AgentTemplate,
    AgentTraceEvent,
    SessionStep,
)
from multi_tenant.models import Department, Employee, Tenant


def _popular_trilha(sessao_id, mensagem):
    """Substitui a task e popula a trilha real da sessão criada pela view."""
    sessao = AgentSession.objects.get(pk=sessao_id)
    SessionStep.objects.create(
        session=sessao,
        turn=1,
        action="tool",
        tool="calcular",
        status="done",
        cost=0.001,
    )
    AgentTraceEvent.objects.create(
        session=sessao,
        turn=1,
        tipo="llm",
        no="agente",
        detalhe={"modelo": "fake"},
        custo=0.002,
        duracao_ms=150,
    )


class ChatTesteLogsTests(TestCase):
    """POST /chat-teste-logs/ devolve 200 com steps e trace serializáveis."""

    def setUp(self):
        tenant = Tenant.objects.create(name="Empresa Logs", active_plan_status="ACTIVE")
        dep = Department.objects.create(tenant=tenant, name="TI")
        user = User.objects.create_user(username="super", password="admin123", is_staff=True)
        Employee.objects.create(user=user, department=dep, is_tenant_admin=True)
        self.client.force_login(user)
        self.template = AgentTemplate.objects.create(
            department=dep, name="Agente", life_status="ATIVO"
        )

    def _post(self, side_effect=None):
        with patch("agente_runtime.tasks.executar_sessao") as fake:
            if side_effect is not None:
                fake.side_effect = side_effect
            return self.client.post(
                reverse("interface_no_code:chat_teste_logs", args=[self.template.id]),
                {"mensagem": "teste"},
            )

    def test_retorna_200_com_campos_reais(self):
        """Steps/trace nos campos do modelo (antes: FieldError → 500)."""
        resp = self._post(side_effect=_popular_trilha)
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["status"], "ok")

        step = data["steps"][0]
        self.assertEqual(step["action"], "tool")
        self.assertEqual(step["tool"], "calcular")
        self.assertEqual(step["status"], "done")
        self.assertIn("cost", step)
        self.assertIn("created_at", step)

        evento = data["trace"][0]
        self.assertEqual(evento["tipo"], "llm")
        self.assertEqual(evento["no"], "agente")
        self.assertEqual(evento["detalhe"], {"modelo": "fake"})
        self.assertEqual(evento["duracao_ms"], 150)
        self.assertIn("custo", evento)

    def test_sem_passos_retorna_listas_vazias(self):
        """Sessão sem trilha devolve 200 com listas vazias (não 500)."""
        resp = self._post()
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["steps"], [])
        self.assertEqual(data["trace"], [])

    def test_mensagem_vazia_retorna_400(self):
        """Validação de entrada preservada: sem mensagem → 400."""
        resp = self.client.post(
            reverse("interface_no_code:chat_teste_logs", args=[self.template.id]),
            {"mensagem": "  "},
        )
        self.assertEqual(resp.status_code, 400)
