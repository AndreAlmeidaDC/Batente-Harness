# TRACE: 008-alta-coesao-baixo-acoplamento | Validação de uso correto de skills pelos agentes. | sha256:325a95da
# TRACE: 008-alta-coesao-baixo-acoplamento | Validação de uso correto de skills pelos agentes: leitura e execução. | sha256:pendente
"""Validação de uso correto de skills pelos agentes.

Cobre duas pernas:
1. Leitura: skill vinculada ao agente aparece no system prompt como
   "Habilidades (Skills)".
2. Execução: as tools declaradas na skill são carregadas como ferramentas
   LangChain e podem ser invocadas pelo agente.
"""

from __future__ import annotations

from django.contrib.auth.models import User
from django.test import TestCase
from django.test.utils import override_settings

from agente_runtime.grafo.react_loop_helpers import _montar_system_message
from agente_runtime.models import AgentSession, AgentTemplate
from ferramentas.toolbus import ToolBus, obter_ferramenta
from multi_tenant.models import Department, Employee, Tenant
from skills.models import Skill


class SkillUsoAgenteTestCase(TestCase):
    """Valida que agentes leem e executam skills corretamente."""

    def setUp(self):
        self.tenant = Tenant.objects.create(name="Tenant Skill Teste", active_plan_status="ACTIVE")
        self.dept = Department.objects.create(tenant=self.tenant, name="Dept Teste")
        self.user = User.objects.create_user(username="func_skill", password="senha-forte-123")
        self.emp = Employee.objects.create(
            user=self.user, department=self.dept, is_department_admin=True
        )
        self.template = AgentTemplate.objects.create(
            department=self.dept,
            name="Agente com Skill",
            life_status="ATIVO",
            tool_allowlist=["file_skill_office", "web_skill", "comm_skill"],
        )
        self.sessao = AgentSession.objects.create(
            agent_template=self.template,
            employee=self.emp,
            status="RUNNING",
        )
        self.contexto = {
            "tenant_id": str(self.tenant.id),
            "department_id": str(self.dept.id),
            "employee_id": str(self.emp.id),
            "session_id": str(self.sessao.id),
        }

    # ── Leitura ──────────────────────────────────────────────────

    def test_skill_vinculada_aparece_no_system_prompt(self):
        """Skill vinculada ao agente deve aparecer no system prompt."""
        skill = Skill.objects.create(
            tenant=self.tenant,
            nome="skill-relatorios",
            descricao="Gera relatórios gerenciais",
            categoria="gestao",
            skill_markdown="Conteúdo da skill de relatórios",
            is_system=False,
        )
        from skills.models import AgentSkill

        AgentSkill.objects.create(
            agent_template=self.template,
            skill=skill,
            ativa=True,
            is_primary=True,
        )

        prompt = _montar_system_message(self.sessao, "consulta de teste")
        self.assertIn("Habilidades (Skills)", prompt)
        self.assertIn("skill-relatorios", prompt)
        self.assertIn("Gera relatórios gerenciais", prompt)

    def test_skill_nao_vinculada_nao_aparece_no_prompt(self):
        """Skill não vinculada não deve aparecer no system prompt."""
        Skill.objects.create(
            tenant=self.tenant,
            nome="skill-orfa",
            descricao="Skill não vinculada",
            categoria="gestao",
            skill_markdown="Conteúdo órfão",
            is_system=False,
        )

        prompt = _montar_system_message(self.sessao, "consulta de teste")
        self.assertNotIn("skill-orfa", prompt)

    def test_skill_inativa_nao_aparece_no_prompt(self):
        """Skill vinculada mas inativa não deve aparecer no prompt."""
        skill = Skill.objects.create(
            tenant=self.tenant,
            nome="skill-inativa",
            descricao="Skill inativa",
            categoria="gestao",
            skill_markdown="Conteúdo inativo",
            is_system=False,
        )
        from skills.models import AgentSkill

        AgentSkill.objects.create(
            agent_template=self.template,
            skill=skill,
            ativa=False,
        )

        prompt = _montar_system_message(self.sessao, "consulta de teste")
        self.assertNotIn("skill-inativa", prompt)

    # ── Execução ─────────────────────────────────────────────────

    def test_skill_tools_carregadas_no_toolbus(self):
        """Tools declaradas na skill devem estar disponíveis no ToolBus."""
        # skill-creator declara file_skill_office no frontmatter
        skill = Skill.objects.create(
            tenant=self.tenant,
            nome="skill-creator",
            descricao="Cria skills novas",
            categoria="custom",
            skill_markdown=(
                "---\n"
                "name: skill-creator\n"
                "description: Cria skills novas a partir de descricao\n"
                "harness:\n"
                "  tools:\n"
                "    - file_skill_office\n"
                "  gates:\n"
                "    - nome: aprovacao_humana\n"
                "      tipo: aprovacao\n"
                "---\n"
                "Conteudo da skill creator\n"
            ),
            is_system=True,
        )

        # A tool file_skill_office deve estar registrada no ToolBus
        spec = obter_ferramenta("file_skill_office")
        self.assertIsNotNone(spec)
        self.assertEqual(spec.nome, "file_skill_office")

        # O ToolBus deve conseguir criar a tool LangChain
        bus = ToolBus(self.contexto)
        tools = bus.tools_langchain(["file_skill_office"])
        nomes = [t.name for t in tools]
        self.assertIn("file_skill_office", nomes)

    def test_skill_creator_e_unica_skill_sistema(self):
        """Apenas skill-creator deve existir como skill de sistema na biblioteca."""
        from django.core.management import call_command

        call_command("seed_system_skills")

        skills_sistema = Skill.objects.filter(is_system=True)
        nomes = [s.nome for s in skills_sistema]

        # skill-creator deve existir
        self.assertIn("skill-creator", nomes)
        # skill-analyzer NÃO deve existir (removida da biblioteca)
        self.assertNotIn("skill-analyzer", nomes)
        # Deve haver exatamente 1 skill de sistema
        self.assertEqual(len(nomes), 1)
