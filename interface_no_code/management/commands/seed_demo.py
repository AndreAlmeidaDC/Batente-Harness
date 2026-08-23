"""Seed de dados demo para testes de usabilidade.

Cria um tenant ativo com plano, departamento, usuário (senha `admin123`),
um agente demo compilado e uma sessão de exemplo. Idempotente: não duplica
dados em execuções repetidas.
"""

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

from agente_runtime.models import AgentTemplate, AgentSession
from billing_byok.models import BillingPlan, TenantByokConfig
from multi_tenant.models import Department, Employee, Tenant

SKILL_DEMO = """---
name: analista-dados
description: Analisa planilhas e dados com SQL deterministico.
harness:
  blueprint: analista_dados
  tools: [analise_sql]
  gates:
    - nome: aprovar_exportacao
      tipo: aprovacao
      condicao: exportacao de dados exige aprovacao
  verifiers: [presenca_arquivo]
  max_turns: 20
  budget_limit: 25.0
  model:
    provider: openai
    model_name: gpt-4o-mini
---
# Analista de dados

Voce e o analista de dados da empresa. Quando precisar exportar qualquer
informacao, solicite aprovacao do funcionario antes de seguir.
"""


class Command(BaseCommand):
    """Semeia dados demo para navegacao e testes de usabilidade."""

    help = "Cria dados demo (tenant, plano, usuario, agente) para testes de usabilidade."

    def handle(self, *args, **options):
        tenant, _ = Tenant.objects.get_or_create(
            name="Empresa Demo", defaults={"active_plan_status": "ACTIVE"}
        )
        plano, _ = BillingPlan.objects.get_or_create(
            name="Plano Pro",
            defaults={
                "price_monthly": 199.00,
                "max_departments": 5,
                "max_agents_per_dept": 10,
                "allow_custom_llm_provider": True,
                "allow_external_mcp": True,
            },
        )
        TenantByokConfig.objects.get_or_create(
            tenant=tenant,
            defaults={
                "plan": plano,
                "max_monthly_budget": 500.00,
            },
        )
        dep, _ = Department.objects.get_or_create(tenant=tenant, name="Financeiro")

        user, criado = User.objects.get_or_create(
            username="demo",
            defaults={"first_name": "Ana", "last_name": "Demo", "email": "ana@demo.local"},
        )
        if criado:
            user.set_password("admin123")
            user.save()
        emp, _ = Employee.objects.get_or_create(
            user=user, department=dep, defaults={"is_department_admin": True}
        )

        template, _ = AgentTemplate.objects.update_or_create(
            department=dep,
            name="Analista de Dados",
            defaults={
                "persona_prompt": "Você analisa planilhas com SQL e pede aprovação para exportar.",
                "life_status": "PRONTO",
                "created_by": emp,
            },
        )
        from agente_runtime.especificacao.skill_parser import parsear_skill
        from pathlib import Path
        import tempfile

        arquivo = tempfile.NamedTemporaryFile("w", suffix=".md", encoding="utf-8", delete=False)
        arquivo.write(SKILL_DEMO)
        arquivo.close()
        spec = parsear_skill(Path(arquivo.name))
        template.spec_json = spec.model_dump(mode="json")
        template.blueprint = spec.blueprint
        template.tool_allowlist = sorted(spec.ferramentas_permitidas())
        template.gates_config = [g.model_dump(mode="json") for g in spec.gates]
        template.output_schema = spec.output_schema or {}
        template.save()

        if not AgentSession.objects.filter(agent_template=template, employee=emp).exists():
            AgentSession.objects.create(agent_template=template, employee=emp, max_turns=20)

        self.stdout.write(
            self.style.SUCCESS(
                "Dados demo prontos. Login: demo / admin123 — http://127.0.0.1:8000/login/"
            )
        )