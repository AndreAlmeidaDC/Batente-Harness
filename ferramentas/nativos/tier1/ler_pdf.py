# TRACE: 008-alta-coesao-baixo-acoplamento | Tool: extração texto PDF | sha256:d0e02b39
"""Tool nativa: ler_pdf - Extrai texto de arquivos PDF com seleção de páginas."""

from __future__ import annotations

from pydantic import BaseModel, Field

from ferramentas.caminhos import com_caminhos
from ferramentas.toolbus import registrar_tool


def _parsear_paginas(especificacao: str, total: int) -> list[int]:
    if especificacao == "todas":
        return list(range(total))
    paginas = set()
    for parte in especificacao.split(","):
        parte = parte.strip()
        if "-" in parte:
            inicio, fim = parte.split("-", 1)
            paginas.update(range(int(inicio) - 1, min(int(fim), total)))
        else:
            idx = int(parte) - 1
            if 0 <= idx < total:
                paginas.add(idx)
    return sorted(paginas)


class LerPDF(BaseModel):
    caminho: str = Field(description="Caminho do arquivo PDF")
    paginas: str = Field(default="todas", description="todas, 1, 1-3, 1,3,5")
    max_chars: int = Field(default=50000, description="Limite de caracteres")


@registrar_tool(
    nome="ler_pdf",
    descricao="Extrai texto de arquivos PDF com seleção de páginas.",
    esquema=LerPDF,
    categoria="nativo",
)
@com_caminhos("caminho")
def ler_pdf(
    caminho: str, paginas: str = "todas", max_chars: int = 50000, ctx: dict | None = None
) -> dict:
    try:
        import pymupdf
    except ImportError:
        return {"erro": "pymupdf não instalado"}
    try:
        doc = pymupdf.open(caminho)
    except Exception as e:
        return {"erro": f"Não foi possível abrir o PDF: {e}"}

    total = len(doc)
    indices = _parsear_paginas(paginas, total)
    texto_parts = []
    chars_total = 0

    for idx in indices:
        if idx >= total:
            continue
        pagina_texto = doc[idx].get_text()
        if chars_total + len(pagina_texto) > max_chars:
            texto_parts.append(pagina_texto[: max_chars - chars_total])
            break
        texto_parts.append(pagina_texto)
        chars_total += len(pagina_texto)

    doc.close()
    return {
        "arquivo": caminho,
        "total_paginas": total,
        "paginas_extraidas": len(indices),
        "texto": "".join(texto_parts),
        "chars_total": chars_total,
    }
