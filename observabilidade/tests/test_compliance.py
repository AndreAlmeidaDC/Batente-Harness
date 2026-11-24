# TRACE: 008-alta-coesao-baixo-acoplamento | Testes de observabilidade: compliance | sha256:7e0606e9
from __future__ import annotations

import uuid
from datetime import timedelta

from django.contrib.auth.models import User
from django.test import TestCase
from django.utils import timezone

from observabilidade.compliance import anonymizar_logs, exportar_dados, gerar_dpia, limpar_retidos


def _criar_tenant_dept():
    from multi_tenant.models import Department, Tenant

    t = Tenant.objects.create(name="Tenant Teste")
    d = Department.objects.create(name="Dept Teste", tenant=t)
    return t, d


def _criar_session(tenant, department):
    from agente_runtime.models import AgentSession, AgentTemplate, Employee

    user = User.objects.create_user(username=f"u-{uuid.uuid4().hex[:6]}", password="test")
    emp = Employee.objects.create(user=user, department=department)
    tpl = AgentTemplate.objects.create(name="Ag", department=department, persona_prompt="P")
    ses = AgentSession.objects.create(agent_template=tpl, employee=emp, state_data={})
    return ses, emp


class TesteAnonymizarLogs(TestCase):
    def setUp(self):
        self.tenant, self.department = _criar_tenant_dept()

    def testa_anonimiza(self):
        from agente_runtime.models import AgentTraceEvent

        ses, emp = _criar_session(self.tenant, self.department)
        evt = AgentTraceEvent.objects.create(
            session=ses,
            turn=1,
            tipo="llm",
            detalhe={"employee_id": str(emp.id), "prompt": "oi"},
            custo=0,
        )
        evt.created_at = timezone.now() - timedelta(days=100)
        evt.save(update_fields=["created_at"])
        count = anonymizar_logs(str(self.tenant.id))
        evt.refresh_from_db()
        self.assertEqual(count, 1)
        self.assertNotIn("employee_id", evt.detalhe)
        self.assertIn("employee_id_hash", evt.detalhe)
        self.assertEqual(evt.detalhe["prompt"], "[DADOS PESSOAIS REMOVIDOS]")

    def testa_anonimiza_cpf_em_prompt_e_metadata(self):
        from agente_runtime.models import AgentTraceEvent

        ses, emp = _criar_session(self.tenant, self.department)
        evt = AgentTraceEvent.objects.create(
            session=ses,
            turn=2,
            tipo="llm",
            detalhe={
                "employee_id": str(emp.id),
                "prompt": "CPF do cliente: 12345678909 e nome: Joao",
                "metadata": {"cpf": "12345678909", "status": "ok"},
            },
            custo=0,
        )
        evt.created_at = timezone.now() - timedelta(days=120)
        evt.save(update_fields=["created_at"])

        count = anonymizar_logs(str(self.tenant.id))
        evt.refresh_from_db()

        self.assertEqual(count, 1)
        self.assertIn("***.***.***-09", evt.detalhe["prompt"])
        self.assertIn("***.***.***-09", str(evt.detalhe["metadata"]))
        self.assertNotIn("12345678909", str(evt.detalhe))

    def testa_nao_anonimiza_recente(self):
        from agente_runtime.models import AgentTraceEvent

        ses, emp = _criar_session(self.tenant, self.department)
        AgentTraceEvent.objects.create(
            session=ses,
            turn=1,
            tipo="llm",
            detalhe={"employee_id": "x"},
            custo=0,
        )
        count = anonymizar_logs(str(self.tenant.id))
        self.assertEqual(count, 0)


class TesteExportarDados(TestCase):
    def testa_vazio(self):
        tid = str(uuid.uuid4())
        d = exportar_dados(tid)
        self.assertEqual(d["tenant_id"], tid)
        self.assertEqual(len(d["trace_events"]), 0)


class TesteLoggingJson(TestCase):
    def testa_log_json_ativo_em_dev(self):
        from harness_base_pme.settings.dev import LOGGING

        self.assertIn("json", LOGGING["formatters"])
        self.assertEqual(LOGGING["handlers"]["console"]["formatter"], "readable")
        self.assertIn(
            "JSONFormatter",
            str(
                LOGGING["formatters"]["json"]["()"]
                if isinstance(LOGGING["formatters"]["json"], dict)
                and "()" in LOGGING["formatters"]["json"]
                else ""
            ),
        )


class TesteLimparRetidos(TestCase):
    """Retencao estritamente por tenant (T181)."""

    def setUp(self):
        self.tenant, self.department = _criar_tenant_dept()
        self.tenant_id = str(self.tenant.id)

    def testa_limpa_antigo(self):
        from agente_runtime.models import AgentTraceEvent

        ses, emp = _criar_session(self.tenant, self.department)
        evt = AgentTraceEvent.objects.create(session=ses, turn=1, tipo="llm", custo=0)
        evt.created_at = timezone.now() - timedelta(days=100)
        evt.save(update_fields=["created_at"])
        removidos = limpar_retidos(self.tenant_id, dias=90)
        self.assertGreaterEqual(removidos["trace_events"], 1)

    def testa_nao_limpa_recente(self):
        from agente_runtime.models import AgentTraceEvent

        ses, emp = _criar_session(self.tenant, self.department)
        AgentTraceEvent.objects.create(session=ses, turn=1, tipo="llm", custo=0)
        removidos = limpar_retidos(self.tenant_id, dias=90)
        self.assertEqual(removidos["trace_events"], 0)

    def testa_dry_run_nao_apaga(self):
        from agente_runtime.models import AgentTraceEvent

        ses, emp = _criar_session(self.tenant, self.department)
        evt = AgentTraceEvent.objects.create(session=ses, turn=1, tipo="llm", custo=0)
        evt.created_at = timezone.now() - timedelta(days=100)
        evt.save(update_fields=["created_at"])

        removidos = limpar_retidos(self.tenant_id, dias=90, dry_run=True)

        self.assertGreaterEqual(removidos["trace_events"], 1)
        self.assertTrue(AgentTraceEvent.objects.filter(pk=evt.pk).exists())

    def testa_exige_tenant_id(self):
        with self.assertRaises(ValueError):
            limpar_retidos("", dias=90)


class TesteGerarDpia(TestCase):
    def testa_gera(self):
        d = gerar_dpia(str(uuid.uuid4()))
        self.assertIn("dados_coletados", d)
        self.assertEqual(d["risco_geral"], "BAIXO")
