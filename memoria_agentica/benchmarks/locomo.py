# TRACE: 008-alta-coesao-baixo-acoplamento | Benchmark LoCoMo — multi-hop recall para memória agêntica. | sha256:9a59aff4
# TRACE: 008-alta-coesao-baixo-acoplamento | Benchmark LoCoMo (multi-hop recall). | sha256:pendente
"""Benchmark LoCoMo — multi-hop recall para memória agêntica.

Implementa o benchmark LoCoMo do CS329Z Lecture 7, que avalia a capacidade
do agente de realizar recall multi-hop a partir de memórias armazenadas.

Critério de aceitação: recall@5 >= 0.8
"""

from __future__ import annotations

from typing import Any


def run_lo_como_benchmark(
    memoria_service,
    queries: list[dict[str, Any]],
) -> dict[str, float]:
    """Executa o benchmark LoCoMo.

    Args:
        memoria_service: Instância de MemoriaService.
        queries: Lista de queries com resposta esperada.
            Formato: {"query": str, "resposta_esperada": str}

    Returns:
        Dict com métricas de recall@1, recall@3, recall@5.
    """
    total = len(queries)
    if total == 0:
        return {"recall@1": 0.0, "recall@3": 0.0, "recall@5": 0.0}

    hits_at_1 = 0
    hits_at_3 = 0
    hits_at_5 = 0

    for query in queries:
        resultados = memoria_service.recuperar_memorias(
            query=query["query"],
            limite=5,
        )
        resultados_textos = [getattr(r, "text", str(r)).lower() for r in resultados]
        resposta_esperada = query["resposta_esperada"].lower()

        if any(resposta_esperada in texto for texto in resultados_textos[:1]):
            hits_at_1 += 1
        if any(resposta_esperada in texto for texto in resultados_textos[:3]):
            hits_at_3 += 1
        if any(resposta_esperada in texto for texto in resultados_textos[:5]):
            hits_at_5 += 1

    return {
        "recall@1": hits_at_1 / total,
        "recall@3": hits_at_3 / total,
        "recall@5": hits_at_5 / total,
    }


def gerar_queries_lo_como() -> list[dict[str, Any]]:
    """Gera queries de exemplo para o benchmark LoCoMo.

    Returns:
        Lista de queries com resposta esperada.
    """
    return [
        {
            "query": "Qual é a preferência do usuário sobre formato de relatório?",
            "resposta_esperada": "coluna de desconto",
        },
        {
            "query": "Qual departamento o agente suporta?",
            "resposta_esperada": "vendas",
        },
    ]
