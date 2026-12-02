# TRACE: 008-alta-coesao-baixo-acoplamento | Tool: gráficos matplotlib | sha256:838e1cb2
"""Tool nativa: criar_grafico - Gera gráfico PNG a partir de dados."""

from __future__ import annotations

from pydantic import BaseModel, Field

from ferramentas.caminhos import com_caminhos
from ferramentas.toolbus import registrar_tool


class CriarGrafico(BaseModel):
    dados: list[dict] = Field(description="Dados: [{'label': 'A', 'valor': 10}, ...]")
    tipo: str = Field(default="barras", description="barras, pizza, linha, dispersao")
    titulo: str = Field(default="Gráfico", description="Título do gráfico")
    caminho: str = Field(default="grafico.png", description="Caminho de saída (PNG)")
    largura: int = Field(default=800, description="Largura em pixels")
    altura: int = Field(default=500, description="Altura em pixels")


@registrar_tool(
    nome="criar_grafico",
    descricao="Gera gráfico PNG (barras, pizza, linha, dispersão) a partir de dados.",
    esquema=CriarGrafico,
    categoria="nativo",
)
@com_caminhos("caminho", escrita=True)
def criar_grafico(
    dados: list[dict],
    tipo: str = "barras",
    titulo: str = "Gráfico",
    caminho: str = "grafico.png",
    largura: int = 800,
    altura: int = 500,
    ctx: dict | None = None,
) -> dict:
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return {"erro": "matplotlib não instalado"}

    try:
        labels = [d.get("label", d.get("nome", "")) for d in dados]
        valores = [d.get("valor", d.get("value", 0)) for d in dados]

        fig, ax = plt.subplots(figsize=(largura / 100, altura / 100))

        if tipo == "barras":
            ax.bar(labels, valores)
        elif tipo == "pizza":
            ax.pie(valores, labels=labels, autopct="%1.1f%%")
        elif tipo == "linha":
            ax.plot(labels, valores, marker="o")
        elif tipo == "dispersao":
            x = [d.get("x", i) for i, d in enumerate(dados)]
            ax.scatter(x, valores)
        else:
            ax.bar(labels, valores)

        ax.set_title(titulo)
        plt.tight_layout()
        fig.savefig(caminho, dpi=100)
        plt.close(fig)
        return {"arquivo": caminho, "tipo": tipo, "pontos": len(dados)}
    except Exception as e:
        return {"erro": f"Erro ao criar gráfico: {e}"}
