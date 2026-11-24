# TRACE: 008-alta-coesao-baixo-acoplamento | Benchmark LongMemEval-v2 — recall de detalhes para memória agêntica. | sha256:c131b7dd
# TRACE: 008-alta-coesao-baixo-acoplamento | Benchmark LongMemEval-v2 (recall de detalhes). | sha256:pendente
"""Benchmark LongMemEval-v2 — recall de detalhes para memória agêntica.

Implementa o benchmark LongMemEval-v2 do CS329Z Lecture 7, que avalia a
capacidade do agente de reter detalhes específicos ao longo do tempo.

Critério de aceitação: recall@3 >= 0.85
"""

from __future__ import annotations

from typing import Any


def run_longmem_eval_v2(
    memoria_service,
    queries: list[dict[str, Any]],
) -> dict[str, float]:
    """Executa o benchmark LongMemEval-v2.

    Args:
        memoria_service: Instância de MemoriaService.
        queries: Lista de queries com resposta esperada.

    Returns:
        Dict com métrica de recall@3.
    """
    total = len(queries)
    if total == 0:
        return {"recall@3": 0.0}

    hits_at_3 = 0
    for query in queries:
        resultados = memoria_service.recuperar_memorias(
            query=query["query"],
            limite=3,
        )
        resultados_textos = [getattr(r, "text", str(r)).lower() for r in resultados]
        resposta_esperada = query["resposta_esperada"].lower()

        if any(resposta_esperada in texto for texto in resultados_textos):
            hits_at_3 += 1

    return {
        "recall@3": hits_at_3 / total,
    }


def gerar_queries_longmem_v2() -> list[dict[str, Any]]:
    """Gera queries de exemplo para o benchmark LongMemEval-v2.

    Returns:
        Lista de queries com resposta esperada.
    """
    return [
        {
            "query": "Qual é o detalhe específico sobre o relatório de vendas?",
            "resposta_esperada": "coluna de desconto",
        },
    ]
