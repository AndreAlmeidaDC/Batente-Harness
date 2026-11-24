# TRACE: 008-alta-coesao-baixo-acoplamento | Tool: split PDF | sha256:cac871dc
"""Tool nativa: dividir_pdf - Extrai páginas específicas de um PDF para novo arquivo."""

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


class DividirPDF(BaseModel):
    caminho: str = Field(description="PDF de entrada")
    paginas: str = Field(description="Páginas para extrair (ex: 1-3, 5, 7-9)")


@registrar_tool(
    nome="dividir_pdf",
    descricao="Extrai páginas específicas de um PDF para um novo arquivo.",
    esquema=DividirPDF,
    categoria="nativo",
)
@com_caminhos("caminho")
def dividir_pdf(caminho: str, paginas: str, ctx: dict | None = None) -> dict:
    try:
        import pymupdf
    except ImportError:
        return {"erro": "pymupdf não instalado"}
    try:
        doc = pymupdf.open(caminho)
        saida = caminho.replace(".pdf", "_extraido.pdf")
        saida_doc = pymupdf.open()
        indices = _parsear_paginas(paginas, len(doc))
        for idx in indices:
            saida_doc.insert_pdf(doc, from_page=idx, to_page=idx)
        saida_doc.save(saida)
        saida_doc.close()
        doc.close()
        return {"arquivo": saida, "paginas_extraidas": len(indices)}
    except Exception as e:
        return {"erro": f"Erro ao dividir PDF: {e}"}
