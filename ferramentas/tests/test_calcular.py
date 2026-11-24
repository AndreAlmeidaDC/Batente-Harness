# TRACE: 008-alta-coesao-baixo-acoplamento | Testes da ferramenta 'calcular' — avaliador AST sem 'eval' (item 29). | sha256:17ff6415
"""Testes da ferramenta `calcular` — avaliador AST sem `eval` (item 29)."""

from __future__ import annotations

import pytest

from ferramentas.tools_deterministicas import calcular


@pytest.mark.parametrize(
    ("expressao", "esperado"),
    [
        ("2 + 2", 4),
        ("15 * 3.7", 55.5),
        ("100 / 4", 25.0),
        ("(2 + 3) * 4", 20),
        ("10 % 3", 1),
        ("7 // 2", 3),
        ("2 ** 10", 1024),
        ("-5 + 3", -2),
        ("-(2**3)", -8),
    ],
)
def test_calcula_operacoes_basicas(expressao, esperado):
    resultado = calcular(expressao)
    assert "erro" not in resultado
    assert resultado["resultado"] == esperado


def test_expoente_gigante_e_recusado():
    """`9**9**9` nunca é computado — limite de expoente (item 29)."""
    resultado = calcular("9**9**9")
    assert "erro" in resultado
    assert "expoente" in resultado["erro"]


def test_resultado_gigante_e_recusado():
    """Produto que passaria de 10^6 dígitos é recusado (item 29)."""
    resultado = calcular("((10**999)**1000) * ((10**999)**1000)")
    assert "erro" in resultado
    assert "digitos" in resultado["erro"]


def test_chamada_de_funcao_e_bloqueada_pela_regex():
    resultado = calcular("__import__('os')")
    assert resultado == {"erro": "Expressao contem caracteres nao permitidos."}


def test_divisao_por_zero_retorna_erro_amigavel():
    resultado = calcular("1 / 0")
    assert "erro" in resultado
    assert resultado["erro"].startswith("Erro ao calcular:")
