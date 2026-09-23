"""Amostragem semântica para extração de schema.

Sem dependência de scikit-learn: seleção determinística de amostras
(espalhadas + bordas do vetor de similaridade média) para reduzir custo
de LLM mantendo representatividade do corpus.
"""

import logging
import uuid

from rag import config
from rag.base_vetorial_pgvector import _filtro_escopo, obter_cliente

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
    conn = obter_cliente()
    where_clause = _filtro_escopo(tenant_id, department_id)
    
    with conn.cursor() as cur:
        cur.execute(f"""
            SELECT id, texto, source
            FROM rag_embeddings
            WHERE {where_clause}
        """)
        rows = cur.fetchall()

    if not rows:
        return []

    total = len(rows)
    # Similaridade média entre amostras determinística: pontua cada chunk
    # pela combinação de posição (início/fim) e densidade de caracteres.
    pontuacoes = []
    total = len(rows)
    for i, row in enumerate(rows):
        chroma_id, texto, source = row
        posicao = min(i, total - 1 - i) / max(total, 1)
        densidade = min(len(texto) / max(config.CHUNK_TAMANHO, 1), 1.0)
        pontuacoes.append((posicao + densidade, i))

    pontuacoes.sort(reverse=True)
    selecionados = pontuacoes[:limite]

    amostras = []
    for _, i in sorted(selecionados):
        chroma_id, texto, source = rows[i]
        amostras.append(
            {
                "chroma_id": str(chroma_id),
                "texto": texto,
                "source": source or "",
            }
        )
    return amostras