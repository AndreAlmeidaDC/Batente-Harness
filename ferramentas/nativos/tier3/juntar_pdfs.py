# TRACE: 008-alta-coesao-baixo-acoplamento | Tool: merge PDFs | sha256:689c8da6
"""Tool nativa: juntar_pdfs - Junta múltiplos PDFs em um único arquivo."""

from __future__ import annotations

from pydantic import BaseModel, Field

from ferramentas.caminhos import com_caminhos
from ferramentas.toolbus import registrar_tool


class JuntarPDFs(BaseModel):
    arquivos: list[str] = Field(description="Lista de caminhos de PDFs")
    saida: str = Field(description="Caminho de saída")


@registrar_tool(
    nome="juntar_pdfs",
    descricao="Junta múltiplos PDFs em um único arquivo.",
    esquema=JuntarPDFs,
    categoria="nativo",
)
@com_caminhos("arquivos", "saida", escrita=("saida",))
def juntar_pdfs(arquivos: list[str], saida: str, ctx: dict | None = None) -> dict:
    try:
        import pymupdf
    except ImportError:
        return {"erro": "pymupdf não instalado"}
    try:
        saida_doc = pymupdf.open()
        for arq in arquivos:
            doc = pymupdf.open(arq)
            saida_doc.insert_pdf(doc)
            doc.close()
        saida_doc.save(saida)
        saida_doc.close()
        return {"arquivos": len(arquivos), "saida": saida}
    except Exception as e:
        return {"erro": f"Erro ao juntar PDFs: {e}"}
