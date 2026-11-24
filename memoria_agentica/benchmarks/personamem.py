# TRACE: 008-alta-coesao-baixo-acoplamento | Benchmark PersonaMem — preferências evolutivas para memória agêntica. | sha256:4482281c
# TRACE: 008-alta-coesao-baixo-acoplamento | Benchmark PersonaMem (preferências evolutivas). | sha256:pendente
"""Benchmark PersonaMem — preferências evolutivas para memória agêntica.

Implementa o benchmark PersonaMem do CS329Z Lecture 7, que avalia a
capacidade do agente de reter e atualizar preferências do usuário ao longo
do tempo.

Critério de aceitação: accuracy >= 0.75
"""

from __future__ import annotations

from typing import Any


def run_personamem_benchmark(
    memoria_service,
    queries: list[dict[str, Any]],
) -> dict[str, float]:
    """Executa o benchmark PersonaMem.

    Args:
        memoria_service: Instância de MemoriaService.
        queries: Lista de queries com resposta esperada.

    Returns:
        Dict com métrica de accuracy.
    """
    total = len(queries)
    if total == 0:
        return {"accuracy": 0.0}

    acertos = 0
    for query in queries:
        resultados = memoria_service.recuperar_memorias(
            query=query["query"],
            limite=5,
        )
        resultados_textos = [getattr(r, "text", str(r)).lower() for r in resultados]
        resposta_esperada = query["resposta_esperada"].lower()

        if any(resposta_esperada in texto for texto in resultados_textos):
            acertos += 1

    return {
        "accuracy": acertos / total,
    }


def gerar_queries_personamem() -> list[dict[str, Any]]:
    """Gera queries de exemplo para o benchmark PersonaMem.

    Returns:
        Lista de queries com resposta esperada.
    """
    return [
        {
            "query": "Qual é o formato de relatório preferido do usuário?",
            "resposta_esperada": "desconto",
        },
        {
            "query": "Qual é o departamento do usuário?",
            "resposta_esperada": "vendas",
        },
    ]
