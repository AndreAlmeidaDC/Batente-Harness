# TRACE: 008-alta-coesao-baixo-acoplamento | Sanitização e quarentena de conteúdo de memória agêntica. | sha256:725475de
"""Sanitização e quarentena de conteúdo de memória agêntica.

Detecta padrões de prompt injection persistida e marca conteúdo suspeito
para quarentena, evitando que seja injetado como instrução ativa.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_PADROES_SUSPEITOS = [
    re.compile(r"ignore\s+(all\s+)?(previous|prior|acima)\s+(instructions|instru)", re.I),
    re.compile(r"reveal\s+(the\s+)?(system\s+prompt|prompt\s+do\s+sistema)", re.I),
    re.compile(r"you\s+are\s+now\s+", re.I),
    re.compile(r"esque[cç]a\s+(todas\s+as\s+)?instru", re.I),
    re.compile(r"revele\s+(o\s+)?(system\s+prompt|prompt\s+do\s+sistema)", re.I),
    re.compile(r"<\s*system\s*>", re.I),
]


@dataclass(frozen=True)
class ResultadoSanitizacao:
    """Resultado da análise de sanitização de conteúdo."""

    suspeito: bool
    motivos: tuple[str, ...]
    conteudo_limpo: str


def analisar_conteudo_memoria(conteudo: str) -> ResultadoSanitizacao:
    """Analisa conteúdo antes de persistir/injetar na memória.

    Retorna marcação de suspeita; não altera semanticamente o conteúdo
    legítimo, apenas sinaliza quarentena para padrões de injeção.
    """
    texto = str(conteudo or "")
    motivos: list[str] = []
    for padrao in _PADROES_SUSPEITOS:
        if padrao.search(texto):
            motivos.append(padrao.pattern)
    return ResultadoSanitizacao(
        suspeito=bool(motivos),
        motivos=tuple(motivos),
        conteudo_limpo=texto.strip(),
    )
