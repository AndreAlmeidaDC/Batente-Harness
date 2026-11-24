# TRACE: 008-alta-coesao-baixo-acoplamento | Tool: geração DOCX | sha256:8c0076a3
"""Tool nativa: gerar_docx - Gera documento Word (.docx) a partir de texto."""

from __future__ import annotations

from pydantic import BaseModel, Field

from ferramentas.caminhos import com_caminhos
from ferramentas.toolbus import registrar_tool


class GerarDocx(BaseModel):
    caminho: str = Field(description="Caminho de saída (.docx)")
    titulo: str = Field(default="", description="Título do documento")
    conteudo: str = Field(description="Conteúdo texto")


@registrar_tool(
    nome="gerar_docx",
    descricao="Gera documento Word (.docx) a partir de texto.",
    esquema=GerarDocx,
    categoria="nativo",
)
@com_caminhos("caminho", escrita=True)
def gerar_docx(caminho: str, titulo: str = "", conteudo: str = "", ctx: dict | None = None) -> dict:
    try:
        from docx import Document
        from docx.shared import Pt
    except ImportError:
        return {"erro": "python-docx não instalado"}
    try:
        doc = Document()
        if titulo:
            doc.add_heading(titulo, level=1)
        for paragrafo in conteudo.split("\n"):
            if paragrafo.strip():
                doc.add_paragraph(paragrafo)
        doc.save(caminho)
        return {"arquivo": caminho, "titulo": titulo}
    except Exception as e:
        return {"erro": f"Erro ao gerar DOCX: {e}"}
