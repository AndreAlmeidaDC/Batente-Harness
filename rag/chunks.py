# TRACE: 008-alta-coesao-baixo-acoplamento | Divisao de texto em chunks com tamanho e overlap configuraveis. | sha256:5d9943d6
"""Divisao de texto em chunks com tamanho e overlap configuraveis.

Suporta dois modos de chunking:
  - ``caracteres``: divisao por tamanho fixo de caracteres.
  - ``paragrafos``: divisao respeitando quebras de linha dupla.

Suporta dois tipos de overlap:
  - ``quantidade``: valor absoluto (caracteres ou paragrafos).
  - ``percentual``: percentual do tamanho do chunk (1-99%).
"""

from dataclasses import dataclass


@dataclass
class Chunk:
    """Um trecho de texto com sua referencia de origem."""

    texto: str
    indice: int
    origem: str = ""
    documento: str = ""
    pagina: int | None = None
    secao: str = ""
    trecho_inicio: int | None = None
    trecho_fim: int | None = None


def _calcular_overlap_absoluto(tamanho: int, overlap: int, overlap_tipo: str) -> int:
    """Converte o overlap para quantidade absoluta.

    Args:
        tamanho: tamanho do chunk.
        overlap: valor do overlap.
        overlap_tipo: 'quantidade' ou 'percentual'.

    Returns:
        Overlap em quantidade absoluta (caracteres ou paragrafos).
    """
    if overlap_tipo == "percentual":
        percentual = max(1, min(99, overlap))
        return max(1, int(tamanho * percentual / 100))
    return overlap


def _fatiar_por_caracteres(
    texto: str,
    *,
    tamanho: int,
    overlap: int,
    origem: str = "",
    documento: str = "",
    pagina: int | None = None,
    secao: str = "",
) -> list[Chunk]:
    """Divide o texto por tamanho fixo de caracteres com sobreposicao."""
    chunks: list[Chunk] = []
    passo = tamanho - overlap
    if passo <= 0:
        passo = 1
    inicio = 0
    indice = 0
    while inicio < len(texto):
        fim = min(inicio + tamanho, len(texto))
        if fim - inicio > 0:
            trecho = texto[inicio:fim]
            chunks.append(
                Chunk(
                    texto=trecho,
                    indice=indice,
                    origem=origem,
                    documento=documento,
                    pagina=pagina,
                    secao=secao,
                    trecho_inicio=inicio,
                    trecho_fim=fim,
                )
            )
            indice += 1
        inicio += passo
    return chunks


def _fatiar_por_paragrafos(
    texto: str,
    *,
    tamanho: int,
    overlap: int,
    origem: str = "",
    documento: str = "",
    pagina: int | None = None,
    secao: str = "",
) -> list[Chunk]:
    """Divide o texto por paragrafos, agrupando ate `tamanho` paragrafos."""
    paragrafos = [p.strip() for p in texto.split("\n\n") if p.strip()]
    if not paragrafos:
        return []

    passo = tamanho - overlap
    if passo <= 0:
        passo = 1

    chunks: list[Chunk] = []
    inicio = 0
    indice = 0
    while inicio < len(paragrafos):
        fim = min(inicio + tamanho, len(paragrafos))
        trecho = "\n\n".join(paragrafos[inicio:fim])
        if trecho:
            chunks.append(
                Chunk(
                    texto=trecho,
                    indice=indice,
                    origem=origem,
                    documento=documento,
                    pagina=pagina,
                    secao=secao,
                )
            )
            indice += 1
        inicio += passo
    return chunks


def fatiar_texto(
    texto: str,
    *,
    tamanho: int = 1200,
    overlap: int = 20,
    overlap_tipo: str = "percentual",
    modo: str = "caracteres",
    origem: str = "",
    documento: str = "",
    pagina: int | None = None,
    secao: str = "",
) -> list[Chunk]:
    """Divide o texto em chunks com sobreposicao.

    Args:
        texto: conteudo bruto.
        tamanho: tamanho maximo por chunk (caracteres ou paragrafos).
        overlap: sobreposicao (quantidade ou percentual).
        overlap_tipo: ``'quantidade'`` ou ``'percentual'``.
        modo: ``'caracteres'`` ou ``'paragrafos'``.
        origem: referencia de origem (pagina/secao) herdada pelos chunks.
        documento: nome do documento de origem.
        pagina: numero da pagina de origem (se aplicavel).
        secao: secao/capitulo de origem.

    Returns:
        Lista de ``Chunk`` com metadados de origem enriquecidos.
    """
    if tamanho <= 0:
        raise ValueError("tamanho deve ser > 0")

    overlap_abs = _calcular_overlap_absoluto(tamanho, overlap, overlap_tipo)
    if overlap_abs >= tamanho:
        overlap_abs = max(1, tamanho - 1)

    texto = texto.strip()
    if not texto:
        return []

    if modo == "paragrafos":
        return _fatiar_por_paragrafos(
            texto,
            tamanho=tamanho,
            overlap=overlap_abs,
            origem=origem,
            documento=documento,
            pagina=pagina,
            secao=secao,
        )
    return _fatiar_por_caracteres(
        texto,
        tamanho=tamanho,
        overlap=overlap_abs,
        origem=origem,
        documento=documento,
        pagina=pagina,
        secao=secao,
    )
