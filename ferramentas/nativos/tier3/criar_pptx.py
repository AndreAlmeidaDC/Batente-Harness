# TRACE: 008-alta-coesao-baixo-acoplamento | Tool: geração PPTX | sha256:d11c81ea
"""Tool nativa: criar_pptx - Gera apresentação PowerPoint (.pptx)."""

from __future__ import annotations

from pydantic import BaseModel, Field

from ferramentas.caminhos import com_caminhos
from ferramentas.toolbus import registrar_tool


class CriarPPTX(BaseModel):
    caminho: str = Field(description="Caminho de saída (.pptx)")
    titulo: str = Field(description="Título da apresentação")
    slides: list[dict] = Field(description="[{'titulo': '...', 'conteudo': '...'}]")


@registrar_tool(
    nome="criar_pptx",
    descricao="Gera apresentação PowerPoint (.pptx).",
    esquema=CriarPPTX,
    categoria="nativo",
)
@com_caminhos("caminho", escrita=True)
def criar_pptx(caminho: str, titulo: str, slides: list[dict], ctx: dict | None = None) -> dict:
    try:
        from pptx import Presentation
    except ImportError:
        return {"erro": "python-pptx não instalado"}
    try:
        prs = Presentation()
        slide_layout = prs.slide_layouts[0]
        slide = prs.slides.add_slide(slide_layout)
        slide.shapes.title.text = titulo
        for s in slides:
            slide_layout = prs.slide_layouts[1]
            slide = prs.slides.add_slide(slide_layout)
            slide.shapes.title.text = s.get("titulo", "")
            slide.placeholders[1].text = s.get("conteudo", "")
        prs.save(caminho)
        return {"arquivo": caminho, "slides": len(slides) + 1}
    except Exception as e:
        return {"erro": f"Erro ao gerar PPTX: {e}"}
