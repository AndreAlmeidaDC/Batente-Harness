"""Divisão de texto em chunks com tamanho e overlap configuráveis."""

from dataclasses import dataclass


@dataclass
class Chunk:
    """Um trecho de texto com sua referência de origem."""

    texto: str
    indice: int
    origem: str = ""


def fatiar_texto(
    texto: str,
    *,
    tamanho: int = 800,
    overlap: int = 80,
    origem: str = "",
) -> list[Chunk]:
    """Divide o texto em chunks com sobreposição.

    Args:
        texto: conteúdo bruto.
        tamanho: tamanho máximo por chunk (em caracteres).
        overlap: sobreposição entre chunks adjacentes.
        origem: referência de origem (página/seção) herdada pelos chunks.

    Returns:
        Lista de `Chunk`.
    """
    if tamanho <= 0 or overlap < 0 or overlap >= tamanho:
        raise ValueError("tamanho deve ser > 0 e overlap deve estar em [0, tamanho)")

    texto = texto.strip()
    if not texto:
        return []

    chunks: list[Chunk] = []
    passo = tamanho - overlap
    inicio = 0
    indice = 0
    while inicio < len(texto):
        fim = min(inicio + tamanho, len(texto))
        if fim - inicio > 0:
            trecho = texto[inicio:fim]
            chunks.append(Chunk(texto=trecho, indice=indice, origem=origem))
            indice += 1
        inicio += passo
    return chunks