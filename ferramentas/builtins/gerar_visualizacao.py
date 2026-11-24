# TRACE: 008-alta-coesao-baixo-acoplamento | Tool built-in: gerar_visualizacao - gráficos SVG/HTML | sha256:59cc824f
"""Tool built-in: gerar_visualizacao - Gera gráfico HTML/SVG a partir de dados tabulares."""

from __future__ import annotations

from pydantic import BaseModel, Field

from ferramentas.toolbus import registrar_tool


class GerarVisualizacaoSchema(BaseModel):
    dados: list[dict] = Field(description="Linhas de dados (ex.: [{'mes': 'jan', 'total': 10}])")
    tipo: str = Field(default="barra", pattern="^(barra|linha|pizza)$")
    titulo: str = Field(default="", description="Título do gráfico")
    coluna_rotulo: str = Field(default="", description="Nome da coluna usada como rótulo")
    coluna_valor: str = Field(default="", description="Nome da coluna usada como valor")


@registrar_tool(
    nome="gerar_visualizacao",
    descricao="Gera um gráfico (barra, linha ou pizza) em HTML/SVG a partir de dados tabulares.",
    esquema=GerarVisualizacaoSchema,
    categoria="dados",
    requer_aprovacao=False,
)
def gerar_visualizacao(
    dados: list[dict],
    tipo: str = "barra",
    titulo: str = "",
    coluna_rotulo: str = "",
    coluna_valor: str = "",
    ctx: dict | None = None,
):
    from ferramentas.visualizacao import gerar_html, normalizar_dados

    norm = (
        dados
        if dados and "_rotulo" in dados[0]
        else normalizar_dados(dados, coluna_rotulo or None, coluna_valor)
    )
    if not norm:
        return {"erro": "Sem dados suficientes para gerar o gráfico."}
    return {
        "html": gerar_html(norm, tipo=tipo, titulo=titulo),
        "registros": len(norm),
    }
