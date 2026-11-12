# TRACE: 008-alta-coesao-baixo-acoplamento | Compilação + persistência skills (hierarquia empresa→depto→agente) | sha256:46105659
"""Skills reutilizáveis: hierarquia, merge, compilação e persistência.

Hierarquia empresa → departamento → agente, mesmo padrão do RAG.
Mesclagem: tools=união, gates=deduplicados por nome, persona/blueprint=primária,
max_turns/budget=max entre skills.
"""

import logging
import tempfile
from pathlib import Path

from django.utils import timezone

from agente_runtime.especificacao.spec import (
    AgentSpec,
    GateEspec,
    LimiteEspec,
    ModeloEspec,
    ToolSpec,
)
from skills.models import AgentSkill, Skill, SkillAuditEvent, SkillVersion

logger = logging.getLogger(__name__)


# ── Parse de string (não arquivo) ─────────────────────────────────────


def _parsear_de_string(skill_markdown: str) -> AgentSpec:
    """Parseia SKILL.md a partir de uma string (não arquivo)."""
    from agente_runtime.especificacao.skill_parser import SkillInvalida, parsear_skill

    with tempfile.NamedTemporaryFile("w", suffix=".md", encoding="utf-8", delete=False) as tmp:
        tmp.write(skill_markdown)
        tmp_path = Path(tmp.name)

    try:
        return parsear_skill(tmp_path)
    except SkillInvalida:
        raise
    finally:
        tmp_path.unlink(missing_ok=True)


# ── Hierarquia ─────────────────────────────────────────────────────────


def skills_do_agente(agent_template):
    """Resolve skills para o agente: empresa → depto → agente.

    Mesmo nome em escopo diferente = override (último vence).
    Retorna lista de (escopo, skill) ordenada por prioridade crescente.
    """
    tenant = agent_template.department.tenant
    depto = agent_template.department

    # Empresa (department=null)
    skills_empresa = Skill.objects.filter(tenant=tenant, department__isnull=True)
    # Departamento
    skills_depto = Skill.objects.filter(tenant=tenant, department=depto)
    # Agente (via pivot)
    ids_agente = AgentSkill.objects.filter(agent_template=agent_template, ativa=True).values_list(
        "skill_id", flat=True
    )
    skills_agente = Skill.objects.filter(id__in=ids_agente)

    resultado: dict[str, tuple[str, Skill]] = {}
    for s in skills_empresa:
        resultado[s.nome] = ("empresa", s)
    for s in skills_depto:
        resultado[s.nome] = ("departamento", s)
    for s in skills_agente:
        resultado[s.nome] = ("agente", s)

    return [(escopo, s) for escopo, s in resultado.values()]


def _get_primary(escopos: list[tuple[str, Skill]]) -> Skill | None:
    """Retorna a skill marcada como primária no pivot."""
    ids = [s.id for _, s in escopos]
    link = (
        AgentSkill.objects.filter(skill_id__in=ids, is_primary=True).select_related("skill").first()
    )
    return link.skill if link else None


def _skills_de_plugins(agent_template) -> list[tuple[str, Skill]]:
    """Carrega skills de plugins ativos vinculados ao agente.

    Retorna lista de (escopo, skill) no mesmo formato de skills_do_agente.
    As skills de plugins são tratadas como escopo "plugin".
    """
    try:
        from plugin.models import Plugin

        plugins_ativos = agent_template.plugins.filter(status="ACTIVE")
    except Exception:
        return []

    resultado = []
    for plugin in plugins_ativos:
        # Busca componentes de skill do plugin
        skill_components = plugin.components.filter(component_type="skill", is_active=True)

        for comp in skill_components:
            # Lê o SKILL.md content
            content = _ler_skill_content(plugin, comp)
            if not content:
                continue

            # Cria uma Skill em memória (não persistida)
            skill = Skill(
                id=comp.id,
                tenant=agent_template.department.tenant,
                department=agent_template.department,
                nome=f"{plugin.name}:{comp.name}",
                descricao=comp.description or "",
                categoria="custom",
                skill_markdown=content,
            )
            resultado.append(("plugin", skill))

    return resultado


def _ler_skill_content(plugin, comp) -> str | None:
    """Lê conteúdo SKILL.md de um componente de plugin."""
    import os

    # Tenta ler do skill_path
    if comp.skill_path:
        # O skill_path é relativo ao diretório do plugin
        # Para plugins instalados, o diretório está em algum lugar
        # Por agora, tenta encontrar via MANIFEST
        manifest = plugin.manifest_json or {}
        plugin_dir = manifest.get("_plugin_dir")
        if plugin_dir:
            full_path = os.path.join(plugin_dir, comp.skill_path)
            if os.path.exists(full_path):
                with open(full_path, "r", encoding="utf-8") as f:
                    return f.read()

    # Tenta ler do config
    config = comp.config or {}
    return config.get("skill_markdown")


# ── Parse de skill ─────────────────────────────────────────────────────


def _parse(skill: Skill) -> AgentSpec:
    """Parseia o skill_markdown de uma Skill em AgentSpec."""
    return _parsear_de_string(skill.skill_markdown)


# ── Merge ──────────────────────────────────────────────────────────────


def compilar_skills(agent_template):
    """Mescla skills do agente em um AgentSpec único.

    Regras:
    - tools: união (se qualquer skill tem tools=[], resultado é [] = todas)
    - gates: deduplicados por nome, primária sobrescreve
    - persona: da skill primária, ou agent_template.persona_prompt
    - blueprint: da skill primária, ou react_loop
    - output_schema: apenas da primária
    - max_turns/budget: max entre skills
    - modelo: da primária

    Plugins ativos são incluídos automaticamente (skills + tools).
    """
    escopos = skills_do_agente(agent_template)

    # Adiciona skills de plugins ativos
    plugin_escopos = _skills_de_plugins(agent_template)
    if plugin_escopos:
        escopos.extend(plugin_escopos)

    if not escopos:
        return None

    primary_skill = _get_primary(escopos)
    primary_spec = _parse(primary_skill) if primary_skill else None

    # --- tools (união com semântica de vazio) ---
    all_tools: list[str] = []
    any_empty = False
    for _, skill in escopos:
        spec = _parse(skill)
        if not spec.tools:
            any_empty = True
        else:
            all_tools.extend(t.nome for t in spec.tools)
    merged_tools = [] if any_empty else sorted(set(all_tools))

    # --- blueprint (decisão humana via is_primary) ---
    blueprint = primary_spec.blueprint if primary_spec else "react_loop"

    # --- gates (deduplicados por nome, primária vence) ---
    merged_gates: dict[str, GateEspec] = {}
    for _, skill in escopos:
        spec = _parse(skill)
        for g in spec.gates:
            if g.nome not in merged_gates:
                merged_gates[g.nome] = g
    if primary_spec:
        for g in primary_spec.gates:
            merged_gates[g.nome] = g

    # --- output_schema (apenas primária) ---
    output_schema = primary_spec.output_schema if primary_spec else None

    # --- persona (primária ou agent_template.persona_prompt) ---
    persona = primary_spec.persona if primary_spec else agent_template.persona_prompt or ""

    # --- limites (max entre skills) ---
    all_specs = [_parse(s) for _, s in escopos]
    max_turns = max((sp.limites.max_turns for sp in all_specs), default=15)
    budget = max((sp.limites.budget_limit for sp in all_specs), default=10.0)

    # --- modelo (primária) ---
    modelo = primary_spec.modelo if primary_spec else None

    # --- verificadores (união) ---
    all_verificadores = []
    for sp in all_specs:
        all_verificadores.extend(sp.verificadores)

    spec = AgentSpec(
        nome=agent_template.name,
        descricao=primary_spec.descricao if primary_spec else "",
        persona=persona,
        skill_markdown=primary_spec.skill_markdown if primary_spec else "",
        blueprint=blueprint,
        tools=[ToolSpec(nome=t) for t in merged_tools],
        gates=list(merged_gates.values()),
        verificadores=all_verificadores,
        limites=LimiteEspec(max_turns=max_turns, budget_limit=budget),
        output_schema=output_schema,
        modelo=modelo,
    )
    logger.info(
        "Skills compiladas para %s: %d skills, %d tools, %d gates",
        agent_template.name,
        len(escopos),
        len(merged_tools),
        len(merged_gates),
    )
    return spec


# ── Persistência ───────────────────────────────────────────────────────


def persistir_compilacao(agent_template, spec, employee=None):
    """Grava spec no template + cria versão + audit log."""
    agent_template.spec_json = spec.model_dump(mode="json")
    agent_template.blueprint = spec.blueprint
    agent_template.tool_allowlist = sorted(t.nome for t in spec.tools)
    agent_template.gates_config = {"gates": [g.model_dump(mode="json") for g in spec.gates]}
    agent_template.output_schema = spec.output_schema or {}
    agent_template.compiled_at = timezone.now()
    agent_template.life_status = "PRONTO"
    agent_template.save()

    # Versionamento: snapshot de cada skill vinculada
    for link in AgentSkill.objects.filter(agent_template=agent_template, ativa=True).select_related(
        "skill"
    ):
        last_ver = link.skill.versions.order_by("-version_number").first()
        next_num = (last_ver.version_number + 1) if last_ver else 1
        SkillVersion.objects.create(
            skill=link.skill,
            version_number=next_num,
            skill_markdown=link.skill.skill_markdown,
            gates_snapshot=[g.model_dump(mode="json") for g in spec.gates],
            compiled_spec=spec.model_dump(mode="json"),
            criado_por=employee,
        )

    # Audit
    SkillAuditEvent.objects.create(
        skill_id=0,
        agent_template_id=agent_template.id,
        action="skill_compilada",
        after_snapshot={
            "tools": agent_template.tool_allowlist,
            "blueprint": agent_template.blueprint,
        },
        employee=employee,
    )
