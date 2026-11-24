# TRACE: 008-alta-coesao-baixo-acoplamento | Tool: conversão CSV↔Excel | sha256:a974d092
"""Tool nativa: converter_csv_excel - Converte CSV para Excel ou Excel para CSV."""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, Field

from ferramentas.caminhos import com_caminhos
from ferramentas.toolbus import registrar_tool


class ConverterCSVExcel(BaseModel):
    entrada: str = Field(description="Arquivo de entrada")
    saida: str = Field(description="Arquivo de saída")


@registrar_tool(
    nome="converter_csv_excel",
    descricao="Converte CSV para Excel ou Excel para CSV.",
    esquema=ConverterCSVExcel,
    categoria="nativo",
)
@com_caminhos("entrada", "saida", escrita=("saida",))
def converter_csv_excel(entrada: str, saida: str, ctx: dict | None = None) -> dict:
    import pandas as pd

    ext_e = Path(entrada).suffix.lower()
    ext_s = Path(saida).suffix.lower()
    try:
        if ext_e == ".csv" and ext_s in (".xlsx", ".xls"):
            df = pd.read_csv(entrada)
            df.to_excel(saida, index=False, engine="openpyxl")
        elif ext_e in (".xlsx", ".xls") and ext_s == ".csv":
            df = pd.read_excel(entrada)
            df.to_csv(saida, index=False)
        else:
            return {"erro": "Use CSV→Excel ou Excel→CSV"}
        return {"entrada": entrada, "saida": saida, "linhas": len(df)}
    except Exception as e:
        return {"erro": f"Erro na conversão: {e}"}
