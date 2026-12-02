# TRACE: 008-alta-coesao-baixo-acoplamento | Identificadores SQL seguros para o DuckDB (item 27). | sha256:20f4085b
"""Identificadores SQL seguros para o DuckDB (item 27).

Nomes de tabela/coluna vindo do usuário, do cabeçalho de um CSV ou do LLM
não podem entrar em SQL por interpolação: no DuckDB o próprio SQL consegue
ler arquivos do disco do servidor. Este módulo é a única porta de entrada
para montar SQL com identificadores:

- ``validar_identificador`` recusa tudo fora de ``^[A-Za-z_][A-Za-z0-9_]*$``
  (com teto de tamanho) — ``ValueError``, nunca SQL executado.
- ``citar`` valida e envolve em aspas duplas (ANSI) para os pontos que
  interpolam identificadores dinâmicos.
"""

from __future__ import annotations

import re

MAX_IDENTIFICADOR = 256
_PADRAO_IDENTIFICADOR = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def validar_identificador(nome: str) -> str:
    """Valida um nome de tabela/coluna.

    Args:
        nome: identificador vindo de entrada não confiável.

    Returns:
        O próprio nome, quando seguro.

    Raises:
        ValueError: se não for string, estourar o tamanho ou conter
            caracteres fora de ``[A-Za-z0-9_]`` (começando por letra ou ``_``).
    """
    if (
        not isinstance(nome, str)
        or len(nome) > MAX_IDENTIFICADOR
        or not _PADRAO_IDENTIFICADOR.fullmatch(nome)
    ):
        raise ValueError(f"Identificador SQL inválido: {nome!r}")
    return nome


def citar(nome: str) -> str:
    """Valida o identificador e o devolve citado com aspas duplas."""
    validar_identificador(nome)
    return f'"{nome}"'
