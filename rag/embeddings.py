"""Embeddings em CPU via fastembed (ONNX).

Modelo multilíngue configurável (padrão `intfloat/multilingual-e5-small`).
Segue o padrão e5: prefixo ``passage:`` para documentos e ``query:``
para consultas. Sem dependência de GPU.
"""

import logging

from rag import config

logger = logging.getLogger(__name__)

_MODELO = None
_E5 = False


def _obter_modelo():
    """Carrega o modelo de embeddings uma única vez (lazy)."""
    global _MODELO, _E5
    if _MODELO is not None:
        return _MODELO

    from fastembed import TextEmbedding

    nome = config.MODELO_EMBEDDINGS
    _E5 = "e5" in nome.lower() or "e5-" in nome.lower()
    _MODELO = TextEmbedding(model_name=nome)
    return _MODELO


def _preparar(texto: str, consulta: bool = False) -> str:
    """Aplica o prefixo recomendado pelo modelo."""
    texto = texto.strip()
    if _E5:
        return f"query: {texto}" if consulta else f"passage: {texto}"
    return texto


def gerar_embeddings(textos: list[str], *, consulta: bool = False, batch_size: int = 32) -> list[list[float]]:
    """Gera embeddings para uma lista de textos em lotes (CPU).

    Args:
        textos: textos a embutir.
        consulta: se True, aplica o prefixo de consulta (e5).
        batch_size: tamanho do lote de encoding.

    Returns:
        Lista de vetores (list[float]).
    """
    if not textos:
        return []
    modelo = _obter_modelo()
    preparados = [_preparar(t, consulta=consulta) for t in textos]
    vetores = list(modelo.embed(preparados, batch_size=batch_size))
    return [v.tolist() for v in vetores]


def gerar_embedding(texto: str, *, consulta: bool = False) -> list[float]:
    """Gera o embedding de um único texto."""
    return gerar_embeddings([texto], consulta=consulta)[0]