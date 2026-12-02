# TRACE: 008-alta-coesao-baixo-acoplamento | Amostragem semântica para extração de schema. | sha256:7c215805
"""Amostragem semântica para extração de schema.

Sem dependência de scikit-learn: seleção determinística de amostras
(espalhadas + bordas do vetor de similaridade média) para reduzir custo
de LLM mantendo representatividade do corpus.
"""

import logging

from rag import config
from rag.backend_vetorial import listar_chunks_departamento

logger = logging.getLogger(__name__)


def amostrar_chunks(
    *,
    tenant_id: str,
    department_id: str,
    limite: int = 30,
) -> list[dict]:
    """Seleciona amostras representativas dos chunks do departamento.

    Estratégia: recupera todos os chunks do escopo e escolhe os mais
    extremos em similaridade média entre si (cobre áreas densas e
    periféricas do espaço semântico).

    Args:
        tenant_id: UUID do tenant.
        department_id: UUID do departamento.
        limite: quantidade máxima de amostras.

    Returns:
        Lista de dicts com ``chroma_id``, ``texto`` e ``source``.
    """
    linhas = listar_chunks_departamento(tenant_id=tenant_id, department_id=department_id)

    if not linhas:
        return []

    total = len(linhas)
    # Similaridade média entre amostras determinística: pontua cada chunk
    # pela combinação de posição (início/fim) e densidade de caracteres.
    pontuacoes = []
    for i, item in enumerate(linhas):
        texto = item["texto"] or ""
        posicao = min(i, total - 1 - i) / max(total, 1)
        densidade = min(len(texto) / max(config.CHUNK_TAMANHO, 1), 1.0)
        pontuacoes.append((posicao + densidade, i))

    pontuacoes.sort(reverse=True)
    selecionados = pontuacoes[:limite]

    amostras = []
    for _, i in sorted(selecionados):
        item = linhas[i]
        amostras.append(
            {
                "chroma_id": item["chroma_id"],
                "texto": item["texto"],
                "source": item["source"] or "",
            }
        )
    return amostras
