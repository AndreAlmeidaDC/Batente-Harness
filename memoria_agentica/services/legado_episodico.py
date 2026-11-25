# TRACE: 008-alta-coesao-baixo-acoplamento | Compatibilidade de leitura com memória episódica legada. | sha256:f6c34c38
"""Compatibilidade de leitura com memória episódica legada.

Fornece leitura somente-leitura do app ``memoria`` para transição ao
modelo CoALA canônico, sem escrita duplicada.
"""

from __future__ import annotations

from typing import Any


def carregar_memorias_legadas(*, employee_id: str, limite: int = 5) -> list[str]:
    """Carrega memórias episódicas legadas formatadas para injeção.

    Retorna lista de linhas já formatadas com proveniência legada.
    Falha silenciosa para não impactar o turno.
    """
    if not employee_id:
        return []
    try:
        from memoria.models import EpisodicMemory
    except Exception:
        return []
    try:
        memorias = EpisodicMemory.objects.filter(employee_id=employee_id).order_by("-updated_at")[
            :limite
        ]
    except Exception:
        return []

    linhas: list[str] = []
    for memoria in memorias:
        valor = memoria.value
        if isinstance(valor, dict):
            texto_valor = "; ".join(f"{k}={v}" for k, v in valor.items())
        else:
            texto_valor = str(valor)
        chave = str(getattr(memoria, "key", "") or "").strip()
        if not chave and not texto_valor:
            continue
        linhas.append(f"- [legado] {chave}: {texto_valor[:180]}")
    return linhas
