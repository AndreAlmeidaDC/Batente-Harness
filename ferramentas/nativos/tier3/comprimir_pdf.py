# TRACE: 008-alta-coesao-baixo-acoplamento | Tool: compressão PDF | sha256:7c96b141
"""Tool nativa: comprimir_pdf - Remove imagens embutidas para reduzir tamanho do PDF."""

from __future__ import annotations

from pydantic import BaseModel, Field

from ferramentas.caminhos import com_caminhos
from ferramentas.toolbus import registrar_tool


class ComprimirPDF(BaseModel):
    entrada: str = Field(description="PDF de entrada")
    saida: str = Field(description="PDF de saída")


@registrar_tool(
    nome="comprimir_pdf",
    descricao="Remove imagens embutidas para reduzir tamanho do PDF.",
    esquema=ComprimirPDF,
    categoria="nativo",
)
@com_caminhos("entrada", "saida", escrita=("saida",))
def comprimir_pdf(entrada: str, saida: str, ctx: dict | None = None) -> dict:
    try:
        import pymupdf
    except ImportError:
        return {"erro": "pymupdf não instalado"}
    try:
        doc = pymupdf.open(entrada)
        doc.save(saida, garbage=4, deflate=True)
        doc.close()
        return {"entrada": entrada, "saida": saida}
    except Exception as e:
        return {"erro": f"Erro ao comprimir: {e}"}
