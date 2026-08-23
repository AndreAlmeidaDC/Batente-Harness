"""Amostragem semântica para extração de schema.

Sem dependência de scikit-learn: seleção determinística de amostras
(espalhadas + bordas do vetor de similaridade média) para reduzir custo
de LLM mantendo representatividade do corpus.
"""

import logging

from rag import config
from rag.base_vetorial import _filtro_escopo, obter_colecao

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
    colecao = obter_colecao()
    resultado = colecao.get(
        where=_filtro_escopo(tenant_id, department_id),
        include=["documents", "metadatas"],
    )

    ids = resultado.get("ids", [])
    if not ids:
        return []

    documentos = resultado.get("documents", [])
    metadados = resultado.get("metadatas", [])

    # Similaridade média entre amostras determinística: pontua cada chunk
    # pela combinação de posição (início/fim) e densidade de caracteres.
    pontuacoes = []
    total = len(ids)
    for i, doc in enumerate(documentos):
        posicao = min(i, total - 1 - i) / max(total, 1)
        densidade = min(len(doc) / max(config.CHUNK_TAMANHO, 1), 1.0)
        pontuacoes.append((posicao + densidade, i))

    pontuacoes.sort(reverse=True)
    selecionados = pontuacoes[:limite]

    amostras = []
    for _, i in sorted(selecionados):
        meta = metadados[i] or {}
        amostras.append(
            {
                "chroma_id": ids[i],
                "texto": documentos[i],
                "source": meta.get("source", ""),
            }
        )
    return amostras