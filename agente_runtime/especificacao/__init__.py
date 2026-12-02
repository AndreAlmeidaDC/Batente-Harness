# TRACE: 008-alta-coesao-baixo-acoplamento | Especificação declarativa do agente (AgentSpec) e parser de SKILL.md. | sha256:3961c39d
"""Especificação declarativa do agente (AgentSpec) e parser de SKILL.md."""

from agente_runtime.especificacao.skill_parser import (
    SkillInvalida,
    carregar_catalogo,
    parsear_skill,
)
from agente_runtime.especificacao.spec import (
    BLUEPRINTS,
    AgentSpec,
    GateEspec,
    LimiteEspec,
    ModeloEspec,
    ToolSpec,
    VerificadorEspec,
)

__all__ = [
    "AgentSpec",
    "BLUEPRINTS",
    "GateEspec",
    "LimiteEspec",
    "ModeloEspec",
    "ToolSpec",
    "VerificadorEspec",
    "SkillInvalida",
    "parsear_skill",
    "carregar_catalogo",
]
