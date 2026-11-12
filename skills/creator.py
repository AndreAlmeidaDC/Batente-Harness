# TRACE: 008-alta-coesao-baixo-acoplamento | Wizard criação skill | sha256:0ec63a41
"""Skill Creator — gera SKILL.md a partir de descrição em linguagem natural.

Este módulo fornece a lógica para criar skills novas a partir de:
- Descrição do que a skill deve fazer
- Atividades/contexto do usuário
- Configurações de segurança padrão
"""

from textwrap import dedent


# ── Template base para SKILL.md ──────────────────────────────────────

SKILL_TEMPLATE = dedent("""\
---
name: {nome}
description: {descricao}
version: "1.0"
persona: |
  {persona}
harness:
  blueprint: react_loop
  tools:
{tools}
  gates:
    - nome: aprovacao_humana
      tipo: aprovacao
  max_turns: {max_turns}
  budget_limit: {budget}
---

# {titulo}

{conteudo}
""")


# ── Skills pré-definidas por categoria ────────────────────────────────

SKILL_PRESETS = {
    "comunicacao": {
        "tools": ["comm_skill", "email_skill"],
        "persona": "Você é um assistente de comunicação profissional.",
        "max_turns": 10,
        "budget": 3.0,
    },
    "dados": {
        "tools": ["analise_sql", "gerar_visualizacao"],
        "persona": "Você é um analista de dados experiente.",
        "max_turns": 15,
        "budget": 5.0,
    },
    "office": {
        "tools": ["file_skill_office", "file_skill_excel"],
        "persona": "Você é um assistente de produtividade office.",
        "max_turns": 10,
        "budget": 3.0,
    },
    "gestao": {
        "tools": ["supervisao_departamento", "approval_skill"],
        "persona": "Você é um gestor de projetos e pessoas.",
        "max_turns": 12,
        "budget": 5.0,
    },
    "custom": {
        "tools": ["file_skill_office"],
        "persona": "Você é um assistente prestativo e profissional.",
        "max_turns": 10,
        "budget": 3.0,
    },
}


def gerar_skill_markdown(
    nome: str,
    descricao: str,
    categoria: str = "custom",
    atividades: list[str] | None = None,
    tools_extras: list[str] | None = None,
) -> str:
    """Gera SKILL.md a partir de descrição e configurações.

    Args:
        nome: Nome da skill (slug)
        descricao: Descrição do que a skill faz
        categoria: Categoria da skill (comunicacao, dados, office, gestao, custom)
        atividades: Lista de atividades que a skill deve realizar
        tools_extras: Tools adicionais além das padrão da categoria

    Returns:
        String com SKILL.md completo
    """
    preset = SKILL_PRESETS.get(categoria, SKILL_PRESETS["custom"])

    # Gerar persona baseada na descrição
    persona = _gerar_persona(nome, descricao, categoria)

    # Combinar tools
    tools = list(preset["tools"])
    if tools_extras:
        tools.extend(tools_extras)
    tools = sorted(set(tools))

    # Gerar conteúdo baseado nas atividades
    conteudo = _gerar_conteudo(nome, descricao, atividades)

    # Gerar título amigável
    titulo = nome.replace("-", " ").replace("_", " ").title()

    return SKILL_TEMPLATE.format(
        nome=nome,
        descricao=descricao,
        persona=persona,
        tools="\n".join(f"    - {t}" for t in tools),
        max_turns=preset["max_turns"],
        budget=preset["budget"],
        titulo=titulo,
        conteudo=conteudo,
    )


def _gerar_persona(nome: str, descricao: str, categoria: str) -> str:
    """Gera persona baseada na descrição."""
    preset = SKILL_PRESETS.get(categoria, SKILL_PRESETS["custom"])

    # Personalizar persona com a descrição
    persona_base = preset["persona"]
    return f"""{persona_base}
Sua especialidade é: {descricao}.
Você trabalha de forma precisa, seguindo boas práticas e priorizando a qualidade."""


def _gerar_conteudo(nome: str, descricao: str, atividades: list[str] | None = None) -> str:
    """Gera conteúdo markdown da skill."""
    partes = []

    partes.append(f"Esta skill permite: {descricao}.\n")

    if atividades:
        partes.append("## Atividades\n")
        for atividade in atividades:
            partes.append(f"- {atividade}")
        partes.append("")

    partes.append("## Diretrizes\n")
    partes.append("1. Sempre siga as boas práticas da área")
    partes.append("2. Solicite aprovação humana para ações de alto impacto")
    partes.append("3. Documente todas as ações realizadas")
    partes.append("4. Em caso de dúvida, pergunte ao usuário")

    return "\n".join(partes)


def validar_nome_skill(nome: str) -> tuple[bool, str]:
    """Valida se o nome da skill é aceitável.

    Returns:
        (valido, mensagem_de_erro)
    """
    if not nome:
        return False, "Nome não pode ser vazio"

    if len(nome) < 3:
        return False, "Nome deve ter pelo menos 3 caracteres"

    if len(nome) > 100:
        return False, "Nome deve ter no máximo 100 caracteres"

    # Permitir apenas: letras, números, hífen, underscore
    import re

    if not re.match(r"^[a-zA-Z0-9_-]+$", nome):
        return False, "Nome deve conter apenas letras, números, hífen ou underscore"

    # Nomes reservados do sistema
    nomes_reservados = {"skill-creator", "skill-analyzer", "system", "admin"}
    if nome.lower() in nomes_reservados:
        return False, f"'{nome}' é um nome reservado do sistema"

    return True, ""
