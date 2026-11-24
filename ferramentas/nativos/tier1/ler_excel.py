# TRACE: 008-alta-coesao-baixo-acoplamento | Tool: leitura Excel/CSV | sha256:20455202
"""Tool nativa: ler_excel - Lê planilhas Excel ou CSV e retorna dados estruturados."""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, Field

from ferramentas.caminhos import com_caminhos
from ferramentas.toolbus import registrar_tool


class LerExcel(BaseModel):
    caminho: str = Field(description="Caminho .xlsx, .xls ou .csv")
    aba: str = Field(default="", description="Nome da aba (vazio = primeira)")
    limite: int = Field(default=1000, description="Limite de linhas")


@registrar_tool(
    nome="ler_excel",
    descricao="Lê planilhas Excel ou CSV e retorna dados estruturados.",
    esquema=LerExcel,
    categoria="nativo",
)
@com_caminhos("caminho")
def ler_excel(caminho: str, aba: str = "", limite: int = 1000, ctx: dict | None = None) -> dict:
    import pandas as pd

    ext = Path(caminho).suffix.lower()
    try:
        if ext == ".csv":
            df = pd.read_csv(caminho, nrows=limite)
        elif ext in (".xlsx", ".xls"):
            df = pd.read_excel(caminho, sheet_name=aba or 0, nrows=limite)
        else:
            return {"erro": f"Formato não suportado: {ext}"}
        return {
            "arquivo": caminho,
            "colunas": df.columns.tolist(),
            "total_linhas": len(df),
            "dados": df.head(limite).to_dict(orient="records"),
        }
    except Exception as e:
        return {"erro": f"Erro ao ler: {e}"}
