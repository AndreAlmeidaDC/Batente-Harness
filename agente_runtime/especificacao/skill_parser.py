"""Parser de SKILL.md no padrão da Anthropic para AgentSpec.

Skills são a camada de personalidade do agente: o corpo do markdown vira a
persona (prompt) e o frontmatter YAML declara a parte determinística
(blueprint, ferramentas, gates, verificadores, limites e modelo) que o
runtime impõe em código.
"""

from __future__ import annotations

import logging
from pathlib import Path

import yaml

from agente_runtime.especificacao.spec import (
    AgentSpec,
    GateEspec,
    LimiteEspec,
    ModeloEspec,
    ToolSpec,
    VerificadorEspec,
)

logger = logging.getLogger(__name__)

FRONTMATTER_DELIMITADOR = "---"


class SkillInvalida(Exception):
    """SKILL.md sem frontmatter válido ou sem name/description."""


def _dividir_frontmatter(texto: str) -> tuple[dict, str]:
    """Separa o frontmatter YAML do corpo do markdown."""
    linhas = texto.splitlines()
    if not linhas or linhas[0].strip() != FRONTMATTER_DELIMITADOR:
        raise SkillInvalida("SKILL.md deve começar com frontmatter '---'.")
    fim = None
    for i in range(1, len(linhas)):
        if linhas[i].strip() == FRONTMATTER_DELIMITADOR:
            fim = i
            break
    if fim is None:
        raise SkillInvalida("Frontmatter sem delimitar de fechamento.")
    try:
        meta = yaml.safe_load("\n".join(linhas[1:fim])) or {}
    except yaml.YAMLError as exc:
        raise SkillInvalida(f"Frontmatter YAML inválido: {exc}") from exc
    corpo = "\n".join(linhas[fim + 1 :]).strip()
    return meta, corpo


def _ler_meta(valor, chave, padrao=None):
    """Le uma chave da meta retornando o padrão quando ausente."""
    if isinstance(valor, dict) and chave in valor:
        return valor[chave]
    return padrao


def parsear_skill(caminho: Path) -> AgentSpec:
    """Converte um SKILL.md em AgentSpec.

    Requer `name` e `description` no frontmatter (padrão Anthropic). O bloco
    opcional `harness` declara os campos determinísticos.
    """
    texto = caminho.read_text(encoding="utf-8")
    meta, corpo = _dividir_frontmatter(texto)

    nome = meta.get("name")
    descricao = meta.get("description")
    if not nome:
        raise SkillInvalida("Frontmatter sem o campo obrigatório `name`.")
    if not descricao:
        raise SkillInvalida("Frontmatter sem o campo obrigatório `description`.")

    harness = meta.get("harness") or {}

    gates = [
        GateEspec(**g) if isinstance(g, dict) else GateEspec(nome=str(g))
        for g in (_ler_meta(harness, "gates", []) or [])
    ]
    verificadores = [
        VerificadorEspec(**v) if isinstance(v, dict) else VerificadorEspec(tipo=str(v))
        for v in (_ler_meta(harness, "verifiers", []) or [])
    ]
    tools = [
        ToolSpec(nome=str(t)) for t in (_ler_meta(harness, "tools", []) or [])
    ]
    limites_dados = {
        chave: valor
        for chave, valor in {
            "max_turns": _ler_meta(harness, "max_turns"),
            "budget_limit": _ler_meta(harness, "budget_limit"),
            "max_correcoes": _ler_meta(harness, "max_correcoes"),
            "timeout_llm_s": _ler_meta(harness, "timeout_llm_s"),
        }.items()
        if valor is not None
    }
    modelo_dados = _ler_meta(harness, "model")

    spec = AgentSpec(
        nome=str(nome),
        descricao=str(descricao),
        versao=str(meta.get("version") or "1.0"),
        persona=str(meta.get("persona") or corpo[:4000]),
        skill_markdown=corpo,
        blueprint=str(_ler_meta(harness, "blueprint", "react_loop")),
        tools=tools,
        gates=gates,
        verificadores=verificadores,
        limites=LimiteEspec(**limites_dados) if limites_dados else LimiteEspec(),
        output_schema=meta.get("output_schema"),
        modelo=ModeloEspec(**modelo_dados) if isinstance(modelo_dados, dict) else None,
    )
    logger.info("Skill '%s' parseada: %s", spec.nome, spec.resumo())
    return spec


def carregar_catalogo(raiz: Path) -> dict[str, AgentSpec]:
    """Carrega todos os SKILL.md de um catálogo de skills em um dict por nome."""
    catalogo: dict[str, AgentSpec] = {}
    if not raiz.is_dir():
        return catalogo
    for arquivo in sorted(raiz.glob("*/SKILL.md")):
        try:
            spec = parsear_skill(arquivo)
        except SkillInvalida as exc:
            logger.warning("Skill ignorada (%s): %s", arquivo, exc)
            continue
        catalogo[spec.nome] = spec
    return catalogo