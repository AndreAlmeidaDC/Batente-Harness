# TRACE: 008-alta-coesao-baixo-acoplamento | Testes de especificação de agente: AgentSpec e parser de SKILL.md. | sha256:6e94cbbc
"""Testes de especificação de agente: AgentSpec e parser de SKILL.md."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from agente_runtime.especificacao.skill_parser import SkillInvalida, parsear_skill
from agente_runtime.especificacao.spec import AgentSpec, GateEspec, LimiteEspec, VerificadorEspec


def _escrever_skill(tmp_path: Path, corpo: str) -> Path:
    arquivo = tmp_path / "SKILL.md"
    arquivo.write_text(corpo, encoding="utf-8")
    return arquivo


def test_agentspec_valida_limites(tmp_path):
    """Limites de orçamento e turnos devem ser validados."""
    with pytest.raises(ValidationError):
        AgentSpec(nome="x", limites=LimiteEspec(max_turns=300))
    with pytest.raises(ValidationError):
        AgentSpec(nome="x", limites=LimiteEspec(budget_limit=-1.0))


def test_parsear_skill_completa(tmp_path):
    """Um SKILL.md com frontmatter completo produz um AgentSpec coerente."""
    arquivo = _escrever_skill(
        tmp_path,
        """---
name: analista-dados
description: Analisa dados com SQL deterministico sobre DuckDB.
harness:
  blueprint: analista_dados
  tools: [analise_sql, file_skill_office]
  gates:
    - nome: aprovar_exportacao
      tipo: aprovacao
      condicao: exportacao exige aprovacao
  verifiers: [presenca_arquivo]
  max_turns: 20
  budget_limit: 25.0
  model:
    provider: openai
    model_name: gpt-4o-mini
---
# Analista de dados

Voce analisa planilhas com SQL.
""",
    )

    spec = parsear_skill(arquivo)

    assert spec.nome == "analista-dados"
    assert spec.blueprint == "analista_dados"
    assert set(spec.ferramentas_permitidas()) == {"analise_sql", "file_skill_office"}
    assert spec.gates[0].nome == "aprovar_exportacao"
    assert spec.gates[0].tipo == "aprovacao"
    assert [v.tipo for v in spec.verificadores] == ["presenca_arquivo"]
    assert spec.limites.max_turns == 20
    assert spec.limites.budget_limit == 25.0
    assert spec.modelo.model_name == "gpt-4o-mini"


def test_parsear_skill_defaults(tmp_path):
    """Sem frontmatter, os padrões do harness devem ser aplicados."""
    arquivo = _escrever_skill(
        tmp_path,
        """---
name: agente-teste
description: Teste simples.
---
# Teste
""",
    )

    spec = parsear_skill(arquivo)

    assert spec.blueprint == "react_loop"
    assert spec.ferramentas_permitidas() == set()
    assert spec.gates == []
    assert spec.verificadores == []
    assert spec.limites.max_turns == 15
    assert spec.limites.budget_limit == 10.0


def test_parsear_skill_invalida_sem_nome(tmp_path):
    """Skill sem nome deve falhar com erro descritivo."""
    arquivo = _escrever_skill(
        tmp_path,
        """---
description: Sem nome.
---
# Teste
""",
    )

    with pytest.raises(SkillInvalida):
        parsear_skill(arquivo)


def test_gate_aprovacao_regra():
    """Gate de aprovação sem condições explícitas vale para qualquer ação."""
    gate = GateEspec(nome="gate", tipo="aprovacao")
    assert gate.regra_deve_aplicar({}) is True
    assert gate.regra_deve_aplicar({"exportacao": True}) is True


def test_limite_espec_dentro_e_fora():
    """O limite de orçamento deve julgar dentro/fora corretamente."""
    limite = LimiteEspec(budget_limit=10.0)
    assert limite.dentro_do_limite(5.0) is True
    assert limite.dentro_do_limite(12.0) is False


def test_verificador_espec_validacao():
    """Verificador carrega a referência de artefato associada."""
    verificador = VerificadorEspec(tipo="presenca_arquivo", artefato_ref="planilha.xlsx")
    assert verificador.artefato_ref == "planilha.xlsx"
