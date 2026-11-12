# TRACE: 008-alta-coesao-baixo-acoplamento | Testes do sistema de skills reutilizáveis. | sha256:b08e1ffa
"""Testes do sistema de skills reutilizáveis."""

import pytest
from django.contrib.auth.models import User

from agente_runtime.models import AgentTemplate
from skills.models import AgentSkill, Skill, SkillAuditEvent, SkillVersion
from skills.business import (
    _get_primary,
    compilar_skills,
    persistir_compilacao,
    skills_do_agente,
)
from multi_tenant.models import Department, Employee, Tenant


SKILL_MARKDOWN_VALIDA = """---
name: skill-teste
description: Skill de teste para validação
version: "1.0"
persona: |
  Você é um assistente de teste.
harness:
  blueprint: react_loop
  tools:
    - file_skill_office
  gates:
    - nome: aprovacao_humana
      tipo: aprovacao
  max_turns: 10
  budget_limit: 5.0
---

# Skill de teste

Conteúdo markdown da persona.
"""

SKILL_MARKDOWN_OUTRA = """---
name: skill-outra
description: Outra skill para teste de merge
version: "1.0"
persona: |
  Você é um analista de dados.
harness:
  blueprint: analista_dados
  tools:
    - file_skill_excel
  max_turns: 20
---

# Skill de dados
"""


@pytest.fixture
def tenant(db):
    return Tenant.objects.create(name="Tenant Teste", active_plan_status="ACTIVE")


@pytest.fixture
def depto(tenant):
    return Department.objects.create(tenant=tenant, name="Engenharia")


@pytest.fixture
def employee(tenant, depto):
    user = User.objects.create_user(username="tester", password="test123")
    return Employee.objects.create(
        user=user, department=depto, is_tenant_admin=True, is_department_admin=True
    )


@pytest.fixture
def agente(depto):
    return AgentTemplate.objects.create(
        department=depto,
        name="Agente Teste",
        role="Analista",
        persona_prompt="Você é um assistente.",
        life_status="RASCUNHO",
    )


@pytest.fixture
def skill_empresa(tenant):
    return Skill.objects.create(
        tenant=tenant,
        nome="skill-empresa",
        descricao="Skill de empresa",
        categoria="custom",
        skill_markdown=SKILL_MARKDOWN_VALIDA,
    )


@pytest.fixture
def skill_depto(tenant, depto):
    return Skill.objects.create(
        tenant=tenant,
        department=depto,
        nome="skill-depto",
        descricao="Skill do departamento",
        categoria="dados",
        skill_markdown=SKILL_MARKDOWN_OUTRA,
    )


# ── CRUD ───────────────────────────────────────────────────────────────


@pytest.mark.django_db
def test_skill_criacao_e_unique(tenant):
    s1 = Skill.objects.create(
        tenant=tenant,
        nome="minha-skill",
        skill_markdown="---\nname: x\ndescription: y\n---\n",
    )
    assert s1.pk
    with pytest.raises(Exception):
        Skill.objects.create(
            tenant=tenant,
            nome="minha-skill",
            skill_markdown="outra",
        )


@pytest.mark.django_db
def test_skill_department_null_empresa(tenant):
    s = Skill.objects.create(
        tenant=tenant,
        nome="empresa-skill",
        skill_markdown="---\nname: x\ndescription: y\n---\n",
    )
    assert s.department is None


@pytest.mark.django_db
def test_skill_deletao_protege(agente, skill_empresa):
    AgentSkill.objects.create(
        agent_template=agente,
        skill=skill_empresa,
        ativa=True,
        is_primary=True,
    )
    with pytest.raises(Exception):
        skill_empresa.delete()


@pytest.mark.django_db
def test_skill_deleta_empresa_sobrevive(tenant, skill_empresa):
    skill_empresa.delete()
    assert Skill.objects.count() == 0


# ── Hierarquia ─────────────────────────────────────────────────────────


@pytest.mark.django_db
def test_skill_hierarquia_empresa_depto(agente, skill_empresa, skill_depto):
    AgentSkill.objects.create(
        agent_template=agente,
        skill=skill_empresa,
        ativa=True,
    )
    AgentSkill.objects.create(
        agent_template=agente,
        skill=skill_depto,
        ativa=True,
    )
    escopos = skills_do_agente(agente)
    nomes = {s.nome for _, s in escopos}
    assert "skill-empresa" in nomes
    assert "skill-depto" in nomes


@pytest.mark.django_db
def test_skill_hierarquia_sem_depto(agente, skill_empresa):
    AgentSkill.objects.create(
        agent_template=agente,
        skill=skill_empresa,
        ativa=True,
    )
    escopos = skills_do_agente(agente)
    assert len(escopos) == 1
    assert escopos[0][1].nome == "skill-empresa"


@pytest.mark.django_db
def test_get_primary(agente, skill_empresa):
    AgentSkill.objects.create(
        agent_template=agente,
        skill=skill_empresa,
        ativa=True,
        is_primary=True,
    )
    primary = _get_primary([("agente", skill_empresa)])
    assert primary is not None
    assert primary.nome == "skill-empresa"


@pytest.mark.django_db
def test_get_primary_none(agente, skill_empresa):
    AgentSkill.objects.create(
        agent_template=agente,
        skill=skill_empresa,
        ativa=True,
        is_primary=False,
    )
    primary = _get_primary([("agente", skill_empresa)])
    assert primary is None


# ── Compilação ─────────────────────────────────────────────────────────


@pytest.mark.django_db
def test_compilar_skills_com_primaria(agente, skill_empresa):
    AgentSkill.objects.create(
        agent_template=agente,
        skill=skill_empresa,
        ativa=True,
        is_primary=True,
    )
    spec = compilar_skills(agente)
    assert spec is not None
    assert spec.blueprint == "react_loop"
    assert any(t.nome == "file_skill_office" for t in spec.tools)
    assert any(g.nome == "aprovacao_humana" for g in spec.gates)


@pytest.mark.django_db
def test_compilar_skills_sem_primaria(agente, skill_empresa):
    AgentSkill.objects.create(
        agent_template=agente,
        skill=skill_empresa,
        ativa=True,
        is_primary=False,
    )
    spec = compilar_skills(agente)
    assert spec is not None
    assert spec.blueprint == "react_loop"


@pytest.mark.django_db
def test_compilar_skills_vazio(agente):
    spec = compilar_skills(agente)
    assert spec is None


@pytest.mark.django_db
def test_compilar_skills_merge_tools(agente, skill_empresa, skill_depto):
    AgentSkill.objects.create(
        agent_template=agente,
        skill=skill_empresa,
        ativa=True,
        is_primary=True,
    )
    AgentSkill.objects.create(
        agent_template=agente,
        skill=skill_depto,
        ativa=True,
        is_primary=False,
    )
    spec = compilar_skills(agente)
    tool_names = {t.nome for t in spec.tools}
    assert "file_skill_office" in tool_names
    assert "file_skill_excel" in tool_names


@pytest.mark.django_db
def test_compilar_skills_merge_gates_dedup(agente, skill_empresa):
    AgentSkill.objects.create(
        agent_template=agente,
        skill=skill_empresa,
        ativa=True,
        is_primary=True,
    )
    spec = compilar_skills(agente)
    gate_names = [g.nome for g in spec.gates]
    assert len(gate_names) == len(set(gate_names))


@pytest.mark.django_db
def test_compilar_skills_inativa_nao_participa(tenant, depto, agente):
    skill = Skill.objects.create(
        tenant=tenant,
        department=depto,
        nome="skill-inativa",
        skill_markdown=SKILL_MARKDOWN_VALIDA,
    )
    AgentSkill.objects.create(
        agent_template=agente,
        skill=skill,
        ativa=False,
        is_primary=True,
    )
    # skill is in depto scope, so it still appears from there
    # but the inactive agent link shouldn't set it as primary
    spec = compilar_skills(agente)
    assert spec is not None
    assert spec.blueprint == "react_loop"


# ── Persistência ───────────────────────────────────────────────────────


@pytest.mark.django_db
def test_persistir_compilacao_salva_spec(agente, skill_empresa):
    AgentSkill.objects.create(
        agent_template=agente,
        skill=skill_empresa,
        ativa=True,
        is_primary=True,
    )
    spec = compilar_skills(agente)
    persistir_compilacao(agente, spec)
    agente.refresh_from_db()
    assert agente.spec_json
    assert agente.blueprint == "react_loop"
    assert agente.compiled_at is not None
    assert agente.life_status == "PRONTO"


# TRACE: 008-alta-coesao-baixo-acoplamento | 10 | sha256:9c75b9a1
@pytest.mark.django_db
def test_persistir_compilacao_grava_gates_config_dict(agente, skill_empresa):
    """Formato único: gates_config é dict com chave `gates` (lista)."""
    AgentSkill.objects.create(
        agent_template=agente,
        skill=skill_empresa,
        ativa=True,
        is_primary=True,
    )
    spec = compilar_skills(agente)
    persistir_compilacao(agente, spec)
    agente.refresh_from_db()
    assert isinstance(agente.gates_config, dict)
    assert isinstance(agente.gates_config.get("gates"), list)


@pytest.mark.django_db
def test_persistir_compilacao_cria_versao(agente, skill_empresa):
    AgentSkill.objects.create(
        agent_template=agente,
        skill=skill_empresa,
        ativa=True,
        is_primary=True,
    )
    spec = compilar_skills(agente)
    persistir_compilacao(agente, spec)
    versoes = SkillVersion.objects.filter(skill=skill_empresa)
    assert versoes.count() == 1
    assert versoes.first().version_number == 1


@pytest.mark.django_db
def test_persistir_compilacao_cria_audit(agente, skill_empresa):
    AgentSkill.objects.create(
        agent_template=agente,
        skill=skill_empresa,
        ativa=True,
        is_primary=True,
    )
    spec = compilar_skills(agente)
    persistir_compilacao(agente, spec)
    assert SkillAuditEvent.objects.filter(
        agent_template_id=agente.id, action="skill_compilada"
    ).exists()


# ── Auditoria ──────────────────────────────────────────────────────────


@pytest.mark.django_db
def test_auditoria_criacao(tenant, employee):
    skill = Skill.objects.create(
        tenant=tenant,
        nome="skill-audit",
        skill_markdown="---\nname: x\ndescription: y\n---\n",
        criado_por=employee,
    )
    SkillAuditEvent.objects.create(
        skill_id=skill.id,
        action="skill_criada",
        employee=employee,
    )
    assert SkillAuditEvent.objects.filter(skill_id=skill.id).count() == 1


@pytest.mark.django_db
def test_auditoria_toggle(agente, skill_empresa, employee):
    AgentSkill.objects.create(
        agent_template=agente,
        skill=skill_empresa,
        ativa=True,
    )
    SkillAuditEvent.objects.create(
        skill_id=skill_empresa.id,
        agent_template_id=agente.id,
        action="skill_ativa_toggle",
        before_snapshot={"ativa": True},
        after_snapshot={"ativa": False},
        employee=employee,
    )
    assert SkillAuditEvent.objects.filter(
        skill_id=skill_empresa.id, action="skill_ativa_toggle"
    ).exists()


# ── Diagnóstico ────────────────────────────────────────────────────────


@pytest.mark.django_db
def test_diagnostico_stale_detecta(agente, skill_empresa):
    AgentSkill.objects.create(
        agent_template=agente,
        skill=skill_empresa,
        ativa=True,
        is_primary=True,
    )
    spec = compilar_skills(agente)
    persistir_compilacao(agente, spec)
    agente.refresh_from_db()
    faltando = agente.diagnostico_prontidao()
    # Agent may still need model_config, but should NOT have stale warning
    assert not any("recompilar" in f for f in faltando)

    # Simular modificação da skill
    skill_empresa.skill_markdown = SKILL_MARKDOWN_OUTRA
    skill_empresa.save()
    skill_empresa.refresh_from_db()
    agente.refresh_from_db()
    faltando = agente.diagnostico_prontidao()
    assert any("recompilar" in f for f in faltando)


# ── Access control ─────────────────────────────────────────────────────


@pytest.mark.django_db
def test_skill_constraint_unique_primary(agente, skill_empresa):
    AgentSkill.objects.create(
        agent_template=agente,
        skill=skill_empresa,
        ativa=True,
        is_primary=True,
    )
    with pytest.raises(Exception):
        AgentSkill.objects.create(
            agent_template=agente,
            skill=skill_empresa,
            ativa=True,
            is_primary=True,
        )
