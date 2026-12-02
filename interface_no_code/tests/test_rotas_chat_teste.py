# TRACE: 008-alta-coesao-baixo-acoplamento | Resolução das rotas de chat-teste do designer (T166). | sha256:922f2548
"""Resolução das rotas de chat-teste do designer (T166).

O catch-all ``designer/<uuid>/<str:acao>/`` (``status_agente``) casava com
``chat-teste``/``chat-teste-logs`` antes das rotas dedicadas — as rotas
ficavam inalcançáveis.
"""

import uuid

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import resolve, reverse

from agente_runtime.models import AgentTemplate
from multi_tenant.models import Department, Employee, Tenant


def test_rota_chat_teste_resolve_para_view_dedicada():
    """``designer/<uuid>/chat-teste/`` resolve para ``chat_teste``."""
    caminho = f"/designer/{uuid.uuid4()}/chat-teste/"
    match = resolve(caminho)
    assert match.url_name == "chat_teste"
    assert match.view_name == "interface_no_code:chat_teste"


def test_rota_chat_teste_logs_resolve_para_view_dedicada():
    """``designer/<uuid>/chat-teste-logs/`` resolve para ``chat_teste_logs``."""
    caminho = f"/designer/{uuid.uuid4()}/chat-teste-logs/"
    match = resolve(caminho)
    assert match.url_name == "chat_teste_logs"
    assert match.view_name == "interface_no_code:chat_teste_logs"


def test_catch_all_continua_resolvendo_acoes_de_status():
    """O catch-all segue ativo para ações reais (ativar/pausar/desativar)."""
    caminho = f"/designer/{uuid.uuid4()}/ativar/"
    match = resolve(caminho)
    assert match.url_name == "status_agente"


class ChatTesteEndpointTests(TestCase):
    """Endpoint resolvido responde o contrato da própria view (405 em GET)."""

    def setUp(self):
        tenant = Tenant.objects.create(name="Empresa TesteRota", active_plan_status="ACTIVE")
        dep = Department.objects.create(tenant=tenant, name="TI")
        user = User.objects.create_user(username="super", password="admin123", is_staff=True)
        Employee.objects.create(user=user, department=dep, is_tenant_admin=True)
        self.client.force_login(user)
        self.template = AgentTemplate.objects.create(
            department=dep, name="Agente", life_status="ATIVO"
        )

    def test_get_chat_teste_retorna_405_da_view_correta(self):
        """GET → 405 JSON (antes: 302 do status_agente com "Acao invalida")."""
        resp = self.client.get(reverse("interface_no_code:chat_teste", args=[self.template.id]))
        self.assertEqual(resp.status_code, 405)

    def test_get_chat_teste_logs_retorna_405_da_view_correta(self):
        """GET do endpoint de logs → 405 JSON (mesma correção de rota)."""
        resp = self.client.get(
            reverse("interface_no_code:chat_teste_logs", args=[self.template.id])
        )
        self.assertEqual(resp.status_code, 405)
