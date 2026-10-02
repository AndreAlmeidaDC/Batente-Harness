# TRACE: 008-alta-coesao-baixo-acoplamento | Tool nativa Tier 1: geração Excel a partir de registros | sha256:08664758
"""Tool nativa: gerar_excel - Cria planilha Excel (.xlsx) a partir de lista de registros."""

from __future__ import annotations

from pydantic import BaseModel, Field
from ferramentas.toolbus import registrar_tool


class GerarExcel(BaseModel):
    caminho: str = Field(description="Caminho de saída (.xlsx)")
    dados: list[dict] = Field(description="Lista de registros")
    nome_aba: str = Field(default="Dados", description="Nome da aba")


@registrar_tool(
    nome="gerar_excel",
    descricao="Cria planilha Excel (.xlsx) a partir de lista de registros.",
    esquema=GerarExcel,
    categoria="nativo",
)
def gerar_excel(
    caminho: str, dados: list[dict], nome_aba: str = "Dados", ctx: dict | None = None
) -> dict:
    import pandas as pd

    try:
        df = pd.DataFrame(dados)
        df.to_excel(caminho, sheet_name=nome_aba, index=False, engine="openpyxl")
        return {"arquivo": caminho, "linhas": len(dados), "colunas": list(df.columns)}
    except Exception as e:
        return {"erro": f"Erro ao gerar: {e}"}
