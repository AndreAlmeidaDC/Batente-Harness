# TRACE: 008-alta-coesao-baixo-acoplamento | Evals de memória agêntica — medição de qualidade antes/depois do dreaming. | sha256:02d41692
# TRACE: 008-alta-coesao-baixo-acoplamento | Evals de memória agêntica. | sha256:pendente
"""Evals de memória agêntica — medição de qualidade antes/depois do dreaming.

Avalia se as memórias armazenadas melhoram a qualidade das respostas do
agente, comparando desempenho antes e depois da execução do dreaming.
"""

from __future__ import annotations

from typing import Any


def avaliar_memoria_antes_depois(
    memoria_service_antes,
    memoria_service_depois,
    queries: list[dict[str, Any]],
) -> dict[str, float]:
    """Compara a qualidade da recuperação de memória antes e depois do dreaming.

    Args:
        memoria_service_antes: Serviço de memória antes do dreaming.
        memoria_service_depois: Serviço de memória depois do dreaming.
        queries: Lista de queries de teste com resposta esperada.

    Returns:
        Dict com métricas de precisão antes e depois, e delta de melhoria.
    """
    total = len(queries)
    if total == 0:
        return {
            "precisao_antes": 0.0,
            "precisao_depois": 0.0,
            "melhoria": 0.0,
        }

    acertos_antes = 0
    acertos_depois = 0

    for query in queries:
        resposta_esperada = query["resposta_esperada"].lower()

        # Antes do dreaming
        resultados_antes = memoria_service_antes.recuperar_memorias(
            query=query["query"],
            limite=5,
        )
        textos_antes = [getattr(r, "text", str(r)).lower() for r in resultados_antes]
        if any(resposta_esperada in texto for texto in textos_antes):
            acertos_antes += 1

        # Depois do dreaming
        resultados_depois = memoria_service_depois.recuperar_memorias(
            query=query["query"],
            limite=5,
        )
        textos_depois = [getattr(r, "text", str(r)).lower() for r in resultados_depois]
        if any(resposta_esperada in texto for texto in textos_depois):
            acertos_depois += 1

    precisao_antes = acertos_antes / total
    precisao_depois = acertos_depois / total
    melhoria = precisao_depois - precisao_antes

    return {
        "precisao_antes": precisao_antes,
        "precisao_depois": precisao_depois,
        "melhoria": melhoria,
        "total_queries": total,
        "acertos_antes": acertos_antes,
        "acertos_depois": acertos_depois,
    }


def gerar_queries_eval_memoria() -> list[dict[str, Any]]:
    """Gera queries de exemplo para evals de memória.

    Returns:
        Lista de queries com resposta esperada.
    """
    return [
        {
            "query": "Qual é a preferência de formato de relatório?",
            "resposta_esperada": "coluna de desconto",
        },
        {
            "query": "Qual é o departamento do usuário?",
            "resposta_esperada": "vendas",
        },
        {
            "query": "Qual é a regra de negócio para descontos?",
            "resposta_esperada": "desconto",
        },
    ]
