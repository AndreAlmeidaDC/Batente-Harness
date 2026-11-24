# TRACE: 008-alta-coesao-baixo-acoplamento | Tool: leitura DOCX | sha256:aed13c54
"""Tool nativa: ler_docx - Extrai texto de documentos Word (.docx)."""

from __future__ import annotations

from pydantic import BaseModel, Field

from ferramentas.caminhos import com_caminhos
from ferramentas.toolbus import registrar_tool


class LerDocx(BaseModel):
    caminho: str = Field(description="Caminho do arquivo Word (.docx)")


@registrar_tool(
    nome="ler_docx",
    descricao="Extrai texto de documentos Word (.docx).",
    esquema=LerDocx,
    categoria="nativo",
)
@com_caminhos("caminho")
def ler_docx(caminho: str, ctx: dict | None = None) -> dict:
    try:
        from docx import Document
    except ImportError:
        return {"erro": "python-docx não instalado"}
    try:
        doc = Document(caminho)
        texto = "\n".join(p.text for p in doc.paragraphs)
        return {"arquivo": caminho, "paragrafos": len(doc.paragraphs), "texto": texto}
    except Exception as e:
        return {"erro": f"Erro ao ler DOCX: {e}"}
