# TRACE: 008-alta-coesao-baixo-acoplamento | Tool: geração PDF texto | sha256:38f6f331
"""Tool nativa: gerar_pdf - Gera PDF a partir de texto simples."""

from __future__ import annotations

from pydantic import BaseModel, Field

from ferramentas.caminhos import com_caminhos
from ferramentas.toolbus import registrar_tool


class GerarPDF(BaseModel):
    caminho: str = Field(description="Caminho de saída (.pdf)")
    titulo: str = Field(default="", description="Título do documento")
    conteudo: str = Field(description="Conteúdo em texto simples")


@registrar_tool(
    nome="gerar_pdf",
    descricao="Gera PDF a partir de texto simples.",
    esquema=GerarPDF,
    categoria="nativo",
)
@com_caminhos("caminho", escrita=True)
def gerar_pdf(caminho: str, titulo: str = "", conteudo: str = "", ctx: dict | None = None) -> dict:
    try:
        import pymupdf
    except ImportError:
        return {"erro": "pymupdf não instalado"}

    try:
        doc = pymupdf.open()
        pagina = doc.new_page(width=595, height=842)  # A4

        y = 72
        if titulo:
            titulo_rect = pymupdf.Rect(72, y, 523, y + 30)
            pagina.insert_textbox(titulo_rect, titulo, fontsize=16, fontname="helv", align=1)
            y += 40

        conteudo_rect = pymupdf.Rect(72, y, 523, 780)
        pagina.insert_textbox(conteudo_rect, conteudo, fontsize=11, fontname="helv")

        doc.save(caminho)
        doc.close()
        return {"arquivo": caminho, "paginas": 1}
    except Exception as e:
        return {"erro": f"Erro ao gerar PDF: {e}"}
