# TRACE: 008-alta-coesao-baixo-acoplamento | Testes de fluxo da interface no-code (usabilidade básica). | sha256:be334def
"""Testes de fluxo da interface no-code (usabilidade básica)."""

from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from agente_runtime.models import AgentSession, AgentTemplate
from billing_byok.models import BillingPlan, TenantByokConfig
from multi_tenant.models import (
    Department,
    Employee,
    ExecutionRequest,
    MachineInstance,
    PolicyRule,
    ResourceScope,
    Tenant,
)
from multi_tenant.services import ExecutionBroker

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
        # Compilar SKILL.md é ação de supervisor (`@requerir_supervisor`, T115):
        # o employee do fluxo do designer é admin do departamento.
        self.emp = Employee.objects.create(user=user, department=self.dep, is_department_admin=True)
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

    def test_home_possui_toggle_mobile_da_sidebar(self):
        """O layout autenticado deve expor um botão de menu lateral para mobile."""
        resp = self.client.get(reverse("interface_no_code:home"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'id="mobile-sidebar-toggle"')
        self.assertContains(resp, 'aria-label="Abrir menu"')

    def test_designer_cria_e_compila_agente(self):
        """Criar rascunho e compilar SKILL valida e ativa o agente (PRONTO)."""
        resp = self.client.get(reverse("interface_no_code:designer"))
        self.assertEqual(resp.status_code, 200)

        resp = self.client.post(
            reverse("interface_no_code:criar_agente"),
            {"nome": "Assistente", "persona_prompt": "oi"},
            follow=True,
        )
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
        with self.captureOnCommitCallbacks(execute=True):
            resp = self.client.post(
                reverse("interface_no_code:nova_sessao"),
                {"agente_id": template.id, "mensagem": "Olá"},
            )
        self.assertEqual(resp.status_code, 302)
        sessao = AgentSession.objects.get(agent_template=template, employee=self.emp)
        self.assertIn(sessao.status, ("COMPLETED", "FAILED"))

        resp = self.client.get(reverse("interface_no_code:chat_agente_sessao", args=[sessao.id]))
        self.assertEqual(resp.status_code, 200)

    def test_chat_post_nao_aceita_sessao_fora_do_escopo(self):
        filial = Department.objects.create(tenant=self.tenant, name="Filial")
        usuario_filial = User.objects.create_user(username="filial", password="x")
        employee_filial = Employee.objects.create(user=usuario_filial, department=filial)
        agente_filial = AgentTemplate.objects.create(
            department=filial,
            name="Agente Filial",
            life_status="PRONTO",
        )
        sessao_filial = AgentSession.objects.create(
            agent_template=agente_filial,
            employee=employee_filial,
        )

        outro_tenant = Tenant.objects.create(name="Outra Empresa", active_plan_status="ACTIVE")
        outro_departamento = Department.objects.create(tenant=outro_tenant, name="Matriz")
        outro_usuario = User.objects.create_user(username="outro", password="x")
        outro_employee = Employee.objects.create(user=outro_usuario, department=outro_departamento)
        outro_agente = AgentTemplate.objects.create(
            department=outro_departamento,
            name="Agente Outra Empresa",
            life_status="PRONTO",
        )
        sessao_outro_tenant = AgentSession.objects.create(
            agent_template=outro_agente,
            employee=outro_employee,
        )

        with patch("agente_runtime.tasks.executar_sessao.delay") as delay:
            for sessao in (sessao_filial, sessao_outro_tenant):
                with self.subTest(session_id=sessao.id):
                    response = self.client.post(
                        reverse("interface_no_code:chat_agente_sessao", args=[sessao.id]),
                        {"mensagem": "mensagem indevida"},
                    )
                    self.assertEqual(response.status_code, 404)

        delay.assert_not_called()

    def test_endpoints_de_sessao_bloqueiam_fora_do_escopo(self):
        filial = Department.objects.create(tenant=self.tenant, name="Filial")
        usuario_filial = User.objects.create_user(username="filial_rel", password="x")
        employee_filial = Employee.objects.create(user=usuario_filial, department=filial)
        agente_filial = AgentTemplate.objects.create(
            department=filial,
            name="Agente Filial Relatorio",
            life_status="PRONTO",
        )
        sessao_filial = AgentSession.objects.create(
            agent_template=agente_filial,
            employee=employee_filial,
        )

        outro_tenant = Tenant.objects.create(name="Outra Empresa Rel", active_plan_status="ACTIVE")
        outro_departamento = Department.objects.create(tenant=outro_tenant, name="Matriz")
        outro_usuario = User.objects.create_user(username="outro_rel", password="x")
        outro_employee = Employee.objects.create(user=outro_usuario, department=outro_departamento)
        outro_agente = AgentTemplate.objects.create(
            department=outro_departamento,
            name="Agente Outra Empresa Rel",
            life_status="PRONTO",
        )
        sessao_outro = AgentSession.objects.create(
            agent_template=outro_agente,
            employee=outro_employee,
        )
        sessao_sistema_outro = AgentSession.objects.create(
            agent_template=outro_agente,
            employee=None,
        )

        for sessao in (sessao_filial, sessao_outro, sessao_sistema_outro):
            with self.subTest(endpoint="relatorio", session_id=sessao.id):
                response = self.client.get(
                    reverse("interface_no_code:relatorio_sessao", args=[sessao.id])
                )
                self.assertEqual(response.status_code, 403)

        agente_sistema = AgentTemplate.objects.create(
            department=self.dep,
            name="Agente Sistema",
            life_status="PRONTO",
        )
        sessao_sistema = AgentSession.objects.create(
            agent_template=agente_sistema,
            employee=None,
        )
        response = self.client.get(
            reverse("interface_no_code:relatorio_sessao", args=[sessao_sistema.id])
        )
        self.assertEqual(response.status_code, 200)

        agente_sistema_filial = AgentTemplate.objects.create(
            department=filial,
            name="Agente Sistema Filial",
            life_status="PRONTO",
        )
        sessao_sistema_filial = AgentSession.objects.create(
            agent_template=agente_sistema_filial,
            employee=None,
        )
        response = self.client.get(
            reverse("interface_no_code:relatorio_sessao", args=[sessao_sistema_filial.id])
        )
        self.assertEqual(response.status_code, 403)

        for sessao in (sessao_filial, sessao_outro):
            with self.subTest(endpoint="ajax", session_id=sessao.id):
                response = self.client.get(
                    reverse("interface_no_code:chat_status_ajax", args=[sessao.id])
                )
                self.assertEqual(response.status_code, 404)
            with self.subTest(endpoint="retry", session_id=sessao.id):
                response = self.client.post(
                    reverse("interface_no_code:retry_sessao", args=[sessao.id])
                )
                self.assertEqual(response.status_code, 404)
            with self.subTest(endpoint="encerrar", session_id=sessao.id):
                response = self.client.post(
                    reverse("interface_no_code:encerrar_sessao", args=[sessao.id])
                )
                self.assertEqual(response.status_code, 404)

    def test_decidir_aprovacao_bloqueia_fora_do_escopo(self):
        outro_tenant = Tenant.objects.create(
            name="Outra Empresa Inbox", active_plan_status="ACTIVE"
        )
        outro_dep = Department.objects.create(tenant=outro_tenant, name="Matriz")
        outro_user = User.objects.create_user(username="outro_inbox", password="x")
        Employee.objects.create(user=outro_user, department=outro_dep)
        machine_outro = MachineInstance.objects.create(
            tenant=outro_tenant,
            user=outro_user,
            instance_key="pc-outro-inbox",
            name="PC Outro",
        )
        scope_outro = ResourceScope.objects.create(
            tenant=outro_tenant,
            name="Escopo outro",
            scope_type="local",
            resource_id="local-outro-inbox",
            path="/srv/outro",
            allowed_departments=["Matriz"],
            allowed_actions=["write"],
            allow_read=True,
            allow_write=True,
        )
        pedido_outro = ExecutionRequest.objects.create(
            tenant=outro_tenant,
            user=outro_user,
            department=outro_dep,
            machine=machine_outro,
            resource_scope=scope_outro,
            action="write",
            payload={"origem": "original"},
            status="pending_policy",
            risk_level="high",
            approval_required=True,
        )

        response = self.client.post(
            reverse("interface_no_code:decidir_aprovacao", args=[pedido_outro.id, "aprovar"]),
        )
        self.assertEqual(response.status_code, 302)
        pedido_outro.refresh_from_db()
        self.assertEqual(pedido_outro.status, "pending_policy")

        outra_dep = Department.objects.create(tenant=self.tenant, name="RH")
        dono_rh = User.objects.create_user(username="dono_rh", password="x")
        Employee.objects.create(user=dono_rh, department=outra_dep)
        machine_rh = MachineInstance.objects.create(
            tenant=self.tenant,
            user=dono_rh,
            instance_key="pc-rh-inbox",
            name="PC RH",
        )
        scope_rh = ResourceScope.objects.create(
            tenant=self.tenant,
            name="Escopo RH",
            scope_type="local",
            resource_id="local-rh-inbox",
            path="/srv/rh",
            allowed_departments=["RH"],
            allowed_actions=["write"],
            allow_read=True,
            allow_write=True,
        )
        pedido_rh = ExecutionRequest.objects.create(
            tenant=self.tenant,
            user=dono_rh,
            department=outra_dep,
            machine=machine_rh,
            resource_scope=scope_rh,
            action="write",
            payload={"origem": "original"},
            status="pending_policy",
            risk_level="high",
            approval_required=True,
        )

        response = self.client.post(
            reverse("interface_no_code:decidir_aprovacao", args=[pedido_rh.id, "editar"]),
            {"novo_payload": '{"origem": "hackeado"}'},
        )
        self.assertEqual(response.status_code, 302)
        pedido_rh.refresh_from_db()
        self.assertEqual(pedido_rh.status, "pending_policy")
        self.assertEqual(pedido_rh.payload, {"origem": "original"})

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

    def test_inbox_exibe_pedidos_de_execucao_pendentes(self):
        """A fila de aprovação do tenant deve aparecer no inbox do supervisor."""
        user = self.emp.user
        machine = MachineInstance.objects.create(
            tenant=self.tenant,
            user=user,
            instance_key="pc-inbox-01",
            name="PC Inbox",
        )
        scope = ResourceScope.objects.create(
            tenant=self.tenant,
            name="Comunicado crítico",
            scope_type="local",
            resource_id="local-inbox-01",
            path="/srv/empresa/financeiro/critico",
            allowed_departments=[self.dep.name],
            allowed_actions=["comm_skill", "write"],
            allow_read=True,
            allow_write=True,
        )
        PolicyRule.objects.create(
            tenant=self.tenant,
            resource_scope=scope,
            department=self.dep,
            machine=machine,
            action="comm_skill",
            decision="require_approval",
            risk_level="high",
        )

        ExecutionBroker().dispatch(
            tenant=self.tenant,
            user=user,
            department=self.dep,
            machine=machine,
            action="comm_skill",
            resource_scope=scope,
            payload={
                "destinatarios": ["financeiro@empresa.com"],
                "assunto": "Aviso",
                "corpo": "Teste",
            },
        )

        resp = self.client.get(reverse("interface_no_code:inbox_aprovacao"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "comm_skill")

    def test_home_conta_aprovacoes_pendentes_de_execucao(self):
        """O dashboard deve mostrar pedidos pendentes de execução segura como aprovações em fila."""
        user = self.emp.user
        machine = MachineInstance.objects.create(
            tenant=self.tenant,
            user=user,
            instance_key="pc-dashboard-01",
            name="PC Dashboard",
        )
        scope = ResourceScope.objects.create(
            tenant=self.tenant,
            name="Arquivo sensível",
            scope_type="local",
            resource_id="local-dashboard-01",
            path="/srv/empresa/financeiro/sensivel",
            allowed_departments=[self.dep.name],
            allowed_actions=["write"],
            allow_read=True,
            allow_write=True,
        )
        PolicyRule.objects.create(
            tenant=self.tenant,
            resource_scope=scope,
            department=self.dep,
            machine=machine,
            action="write",
            decision="require_approval",
            risk_level="high",
        )

        ExecutionBroker().dispatch(
            tenant=self.tenant,
            user=user,
            department=self.dep,
            machine=machine,
            action="write",
            resource_scope=scope,
            payload={"arquivo": "balanco.xlsx"},
        )

        resp = self.client.get(reverse("interface_no_code:home"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "1")

    def test_sequence_page_renders_and_uses_base_layout(self):
        """A página de fluxo sequencial deve renderizar e seguir o layout base (sidebar presente)."""
        resp = self.client.get(reverse("interface_no_code:sequence"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Fluxo sequencial de melhorias")
        self.assertContains(resp, "Dashboard")

    def test_painel_executivo_aggregates_por_departamento(self):
        """O painel executivo deve agregar pedidos por departamento e recurso."""
        user = self.emp.user
        machine = MachineInstance.objects.create(
            tenant=self.tenant,
            user=user,
            instance_key="pc-exec-01",
            name="PC Exec",
        )
        scope = ResourceScope.objects.create(
            tenant=self.tenant,
            name="Drive Exec",
            scope_type="local",
            resource_id="local-exec-01",
            path="/srv/exec",
            allowed_departments=[self.dep.name],
            allowed_actions=["write"],
            allow_read=True,
            allow_write=True,
        )

        # criar pedidos pendentes
        from multi_tenant.models import ExecutionRequest

        ExecutionRequest.objects.create(
            tenant=self.tenant,
            user=user,
            department=self.dep,
            machine=machine,
            resource_scope=scope,
            action="write",
            status="pending_policy",
            risk_level="high",
            approval_required=True,
        )

        resp = self.client.get(reverse("interface_no_code:painel_executivo"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, self.dep.name)
        self.assertContains(resp, "Drive Exec")

    def test_inbox_exibe_formulario_de_edicao_de_payload(self):
        """O inbox deve permitir editar o payload antes da aprovação."""
        user = self.emp.user
        machine = MachineInstance.objects.create(
            tenant=self.tenant,
            user=user,
            instance_key="pc-edit-01",
            name="PC Edit",
        )
        scope = ResourceScope.objects.create(
            tenant=self.tenant,
            name="Arquivo de edição",
            scope_type="local",
            resource_id="local-edit-01",
            path="/srv/empresa/edicao",
            allowed_departments=[self.dep.name],
            allowed_actions=["write"],
            allow_read=True,
            allow_write=True,
        )

        from multi_tenant.models import ExecutionRequest

        ExecutionRequest.objects.create(
            tenant=self.tenant,
            user=user,
            department=self.dep,
            machine=machine,
            resource_scope=scope,
            action="write",
            payload={"arquivo": "relatorio.xlsx"},
            status="pending_policy",
            risk_level="high",
            approval_required=True,
        )

        resp = self.client.get(reverse("interface_no_code:inbox_aprovacao"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'name="novo_payload"')
        self.assertContains(resp, "Editar payload")

    def test_execution_request_high_risk_requires_approver_level(self):
        """Pedidos de alto risco devem exigir aprovador com nível de governança suficiente."""
        user = self.emp.user
        machine = MachineInstance.objects.create(
            tenant=self.tenant,
            user=user,
            instance_key="pc-risk-01",
            name="PC Risk",
        )
        scope = ResourceScope.objects.create(
            tenant=self.tenant,
            name="Operações críticas",
            scope_type="local",
            resource_id="local-risk-01",
            path="/srv/empresa/critico",
            allowed_departments=[self.dep.name],
            allowed_actions=["write"],
            allow_read=True,
            allow_write=True,
        )
        low_level_user = User.objects.create_user(username="analista_low", password="secret")
        Employee.objects.create(user=low_level_user, department=self.dep)

        request = ExecutionRequest.objects.create(
            tenant=self.tenant,
            user=user,
            department=self.dep,
            machine=machine,
            resource_scope=scope,
            action="write",
            payload={"arquivo": "financeiro.xlsx"},
            status="pending_policy",
            risk_level="high",
            approval_required=True,
        )

        result = ExecutionBroker().approve_request(
            execution_request_id=str(request.id),
            approver=low_level_user,
            approved=True,
            reason="Tentativa sem nível adequado",
        )

        self.assertEqual(result["status"], "forbidden")
        request.refresh_from_db()
        self.assertEqual(request.status, "pending_policy")
