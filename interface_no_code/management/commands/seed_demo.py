# TRACE: 008-alta-coesao-baixo-acoplamento | Seed de dados demo para testes de usabilidade. | sha256:74b85cce
"""Seed de dados demo para testes de usabilidade.

Cria um tenant ativo com plano, departamento, usuário (senha `admin123`),
um agente demo compilado e uma sessão de exemplo. Idempotente: não duplica
dados em execuções repetidas.

Guardas de segurança (T104):

* recusa rodar com ``DEBUG=False`` — nunca cria a credencial demo em produção;
* aborta se o tenant "Empresa Demo" já existir com funcionários de terceiros —
  o seed não grava estado de outro tenant.
"""

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError

from agente_runtime.models import AgentSession, AgentTemplate
from billing_byok.models import TenantByokConfig
from billing_byok.services.planos import plano_padrao
from multi_tenant.models import Department, Employee, Tenant
from multi_tenant.onboarding import provisionar_tenant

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
        # Perfil de produção (não `DEBUG`: o pytest-django força DEBUG=False).
        from harness_base_pme.ambiente import em_producao

        if em_producao():
            raise CommandError(
                "seed_demo e exclusivo do perfil de desenvolvimento; "
                "recusado para nao criar credenciais demo em producao."
            )
        tenant_existente = Tenant.objects.unscoped().filter(name="Empresa Demo").first()
        if tenant_existente is not None and (
            Employee.objects.unscoped()
            .filter(department__tenant=tenant_existente)
            .exclude(user__username="demo")
            .exists()
        ):
            raise CommandError(
                "Tenant 'Empresa Demo' ja existe com dados de terceiros; "
                "seed abortado sem gravar nada (estado de outro tenant)."
            )

        user, criado = User.objects.get_or_create(
            username="demo",
            defaults={"first_name": "Ana", "last_name": "Demo", "email": "ana@demo.local"},
        )
        if criado:
            user.set_password("admin123")
            user.save()

        if tenant_existente is not None:
            # Tenant do mesmo dono já existe: completa o que falta sem duplicar.
            # O employee é buscado pelo USUÁRIO (Employee.user é OneToOne):
            # buscá-lo pelo departamento criaria um segundo vínculo e estouraria
            # a unicidade na segunda execução.
            tenant = tenant_existente
            emp = Employee.objects.unscoped().filter(user=user).first()
            if emp is not None:
                dep = emp.department
            else:
                dep = tenant.departments.filter(name="Financeiro").first()
                if dep is None:
                    dep = Department.objects.create(tenant=tenant, name="Financeiro")
                emp = Employee.objects.create(
                    user=user, department=dep, is_department_admin=True, is_tenant_admin=True
                )
            TenantByokConfig.objects.get_or_create(
                tenant=tenant, defaults={"plan": plano_padrao(), "max_monthly_budget": 500.00}
            )
        else:
            provisionado = provisionar_tenant(nome="Empresa Demo", admin_usuario=user)
            tenant = provisionado.tenant
            dep = provisionado.departamento
            emp = provisionado.admin
            provisionado.config.max_monthly_budget = 500.00
            provisionado.config.save(update_fields=["max_monthly_budget"])

        template, _ = AgentTemplate.objects.update_or_create(
            department=dep,
            name="Analista de Dados",
            defaults={
                "persona_prompt": "Você analisa planilhas com SQL e pede aprovação para exportar.",
                "life_status": "PRONTO",
                "created_by": emp,
            },
        )
        import tempfile
        from pathlib import Path

        from agente_runtime.especificacao.skill_parser import parsear_skill

        arquivo = tempfile.NamedTemporaryFile("w", suffix=".md", encoding="utf-8", delete=False)
        arquivo.write(SKILL_DEMO)
        arquivo.close()
        spec = parsear_skill(Path(arquivo.name))
        template.spec_json = spec.model_dump(mode="json")
        template.blueprint = spec.blueprint
        template.tool_allowlist = sorted(spec.ferramentas_permitidas())
        template.gates_config = {"gates": [g.model_dump(mode="json") for g in spec.gates]}
        template.output_schema = spec.output_schema or {}
        template.save()

        if not AgentSession.objects.filter(agent_template=template, employee=emp).exists():
            AgentSession.objects.create(agent_template=template, employee=emp, max_turns=20)

        self.stdout.write(
            self.style.SUCCESS(
                "Dados demo prontos. Login: demo / admin123 — http://127.0.0.1:8000/login/"
            )
        )
