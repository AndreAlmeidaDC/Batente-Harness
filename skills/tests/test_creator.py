# TRACE: 008-alta-coesao-baixo-acoplamento | Testes para o Skill Creator. | sha256:cc020159
"""Testes para o Skill Creator."""

import pytest

from skills.creator import gerar_skill_markdown, validar_nome_skill

# ── Testes de geração ────────────────────────────────────────────────


@pytest.mark.django_db
def test_gerar_skill_markdown_basico():
    """Deve gerar SKILL.md válido a partir de parâmetros básicos."""
    md = gerar_skill_markdown(
        nome="minha-skill",
        descricao="Uma skill de teste",
        categoria="custom",
    )
    assert md.startswith("---")
    assert "name: minha-skill" in md
    assert "description: Uma skill de teste" in md
    assert "harness:" in md
    assert "tools:" in md
    assert "gates:" in md
    assert "---" in md[3:]  # Segundo --- do frontmatter


@pytest.mark.django_db
def test_gerar_skill_markdown_comunicacao():
    """Categoria comunicação deve incluir tools de comunicação."""
    md = gerar_skill_markdown(
        nome="comunicacao-skill",
        descricao="Gerencia comunicações",
        categoria="comunicacao",
    )
    assert "comm_skill" in md


@pytest.mark.django_db
def test_gerar_skill_markdown_dados():
    """Categoria dados deve incluir tools de dados."""
    md = gerar_skill_markdown(
        nome="dados-skill",
        descricao="Analisa dados",
        categoria="dados",
    )
    assert "analise_sql" in md
    assert "gerar_visualizacao" in md


@pytest.mark.django_db
def test_gerar_skill_markdown_com_atividades():
    """Deve incluir atividades no conteúdo."""
    md = gerar_skill_markdown(
        nome="skill-atividades",
        descricao="Faz coisas",
        atividades=["Atividade 1", "Atividade 2"],
    )
    assert "Atividade 1" in md
    assert "Atividade 2" in md


@pytest.mark.django_db
def test_gerar_skill_markdown_com_tools_extras():
    """Deve incluir tools extras além das padrão."""
    md = gerar_skill_markdown(
        nome="skill-extras",
        descricao="Tem tools extras",
        tools_extras=["tool_custom_1", "tool_custom_2"],
    )
    assert "tool_custom_1" in md
    assert "tool_custom_2" in md


# ── Testes de validação de nome ───────────────────────────────────────


@pytest.mark.django_db
def test_validar_nome_skill_valido():
    """Nome válido deve retornar True."""
    ok, msg = validar_nome_skill("minha-skill")
    assert ok is True
    assert msg == ""


@pytest.mark.django_db
def test_validar_nome_skill_vazio():
    """Nome vazio deve retornar False."""
    ok, msg = validar_nome_skill("")
    assert ok is False
    assert "vazio" in msg.lower()


@pytest.mark.django_db
def test_validar_nome_skill_curto():
    """Nome com menos de 3 caracteres deve retornar False."""
    ok, msg = validar_nome_skill("ab")
    assert ok is False
    assert "3 caracteres" in msg


@pytest.mark.django_db
def test_validar_nome_skill_longo():
    """Nome com mais de 100 caracteres deve retornar False."""
    ok, msg = validar_nome_skill("a" * 101)
    assert ok is False
    assert "100 caracteres" in msg


@pytest.mark.django_db
def test_validar_nome_skill_caracteres_invalidos():
    """Nome com caracteres especiais deve retornar False."""
    ok, msg = validar_nome_skill("skill com espaços!")
    assert ok is False
    assert "letras, números" in msg.lower() or "inválido" in msg.lower()


@pytest.mark.django_db
def test_validar_nome_skill_reservado():
    """Nome reservado do sistema deve retornar False."""
    ok, msg = validar_nome_skill("skill-creator")
    assert ok is False
    assert "reservado" in msg.lower()
