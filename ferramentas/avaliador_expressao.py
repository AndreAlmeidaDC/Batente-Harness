# TRACE: 008-alta-coesao-baixo-acoplamento | Avaliador de expressões aritméticas via AST (sem ''eval''). | sha256:e7560852
"""Avaliador de expressões aritméticas via AST (sem ``eval``).

Substitui o ``eval`` da ferramenta ``calcular``: só nós numéricos
(``Constant``/``BinOp``/``UnaryOp``), com limite de expoente e de
tamanho do resultado — expressões como ``9**9**9`` são recusadas em
vez de prender o worker (item 29).
"""

from __future__ import annotations

import ast
import operator

LIMITE_EXPONENTE = 1000
LIMITE_DIGITOS = 10**6

_OP_BINARIOS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}

_OP_UNARIOS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}


class ExpressaoInvalida(ValueError):
    """Expressão fora dos limites ou com nós AST não suportados."""


def _digitos_inteiro(valor: int) -> int:
    """Cota superior de dígitos de ``|valor|`` sem ``str()``.

    O CPython limita ``str(int)`` a 4300 dígitos; usa-se
    ``bit_length * log10(2)`` (30103/100000 como cota por cima).
    """
    if valor == 0:
        return 1
    return (valor.bit_length() * 30103) // 100000 + 1


def _checar_tamanho(resultado: int | float) -> None:
    """Recusa inteiros com mais de ``LIMITE_DIGITOS`` dígitos."""
    if isinstance(resultado, int) and _digitos_inteiro(abs(resultado)) > LIMITE_DIGITOS:
        raise ExpressaoInvalida(f"resultado acima do limite de {LIMITE_DIGITOS} digitos")


def _checar_expoente(expoente: int | float) -> None:
    """Recusa expoentes com ``abs(expoente) > LIMITE_EXPONENTE``."""
    if abs(expoente) > LIMITE_EXPONENTE:
        raise ExpressaoInvalida(f"expoente acima do limite de {LIMITE_EXPONENTE}")


def _estimar_digitos_potencia(base: int, expoente: int) -> int:
    """Cota superior de dígitos de ``base ** expoente`` (sem computar)."""
    return _digitos_inteiro(base) * max(expoente, 1)


def _avaliar(no: ast.AST) -> int | float:
    if isinstance(no, ast.Expression):
        return _avaliar(no.body)
    if isinstance(no, ast.Constant):
        if isinstance(no.value, bool) or not isinstance(no.value, (int, float)):
            raise ExpressaoInvalida("constante nao numerica")
        _checar_tamanho(no.value)
        return no.value
    if isinstance(no, ast.UnaryOp) and type(no.op) in _OP_UNARIOS:
        return _OP_UNARIOS[type(no.op)](_avaliar(no.operand))
    if isinstance(no, ast.BinOp) and type(no.op) in _OP_BINARIOS:
        esquerda = _avaliar(no.left)
        direita = _avaliar(no.right)
        if isinstance(no.op, ast.Pow):
            _checar_expoente(direita)
            if isinstance(esquerda, int) and isinstance(direita, int) and direita >= 0:
                if _estimar_digitos_potencia(esquerda, direita) > LIMITE_DIGITOS:
                    raise ExpressaoInvalida(
                        f"resultado acima do limite de {LIMITE_DIGITOS} digitos"
                    )
        resultado = _OP_BINARIOS[type(no.op)](esquerda, direita)
        _checar_tamanho(resultado)
        return resultado
    raise ExpressaoInvalida(f"operacao nao suportada: {type(no).__name__}")


def avaliar_expressao(expressao: str) -> int | float:
    """Avalia uma expressão aritmética com limites de expoente e tamanho.

    Args:
        expressao: Expressão com números, ``+ - * / // % **``, parênteses
            e unários. Sem identificadores nem chamadas.

    Returns:
        O resultado (``int`` ou ``float``).

    Raises:
        ExpressaoInvalida: sintaxe inválida, operação não suportada ou
            limite de expoente/dígitos excedido.
    """
    try:
        arvore = ast.parse(expressao, mode="eval")
    except SyntaxError as exc:
        raise ExpressaoInvalida("sintaxe invalida") from exc
    return _avaliar(arvore)
