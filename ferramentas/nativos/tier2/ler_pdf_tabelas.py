# TRACE: 008-alta-coesao-baixo-acoplamento | Tool: extração tabelas PDF | sha256:39321a6d
"""Tool nativa: ler_pdf_tabelas - Extrai tabelas de PDF como dados estruturados."""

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


class LerPDFTabelas(BaseModel):
    caminho: str = Field(description="Caminho do PDF")
    paginas: str = Field(default="todas", description="todas, 1, 1-3")


@registrar_tool(
    nome="ler_pdf_tabelas",
    descricao="Extrai tabelas de PDF como dados estruturados.",
    esquema=LerPDFTabelas,
    categoria="nativo",
)
@com_caminhos("caminho")
def ler_pdf_tabelas(caminho: str, paginas: str = "todas", ctx: dict | None = None) -> dict:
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
    tabelas = []

    for idx in indices:
        if idx >= total:
            continue
        pagina = doc[idx]
        for table in pagina.find_tables():
            df = table.to_pandas()
            tabelas.append(
                {
                    "pagina": idx + 1,
                    "colunas": df.columns.tolist(),
                    "dados": df.to_dict(orient="records"),
                }
            )

    doc.close()
    return {"arquivo": caminho, "tabelas_encontradas": len(tabelas), "tabelas": tabelas}
