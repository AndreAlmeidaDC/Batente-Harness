# TRACE: 008-alta-coesao-baixo-acoplamento | Tool nativa Tier 1: formatação moeda BR (R$ 1.234,56) | sha256:4dd72bc2
"""Tool nativa: formatar_moeda_br - Formata valor como moeda brasileira (R$ 1.234,56)."""

from __future__ import annotations

from pydantic import BaseModel, Field
from ferramentas.toolbus import registrar_tool


class FormatarMoedaBR(BaseModel):
    valor: float = Field(description="Valor numérico")
    simbolo: bool = Field(default=True, description="Incluir símbolo R$")


@registrar_tool(
    nome="formatar_moeda_br",
    descricao="Formata valor como moeda brasileira (R$ 1.234,56).",
    esquema=FormatarMoedaBR,
    categoria="nativo",
)
def formatar_moeda_br(valor: float, simbolo: bool = True, ctx: dict | None = None) -> dict:
    negativo = valor < 0
    v = abs(valor)
    inteiro = int(v)
    centavos = int(round((v - inteiro) * 100))
    parte_inteira = f"{inteiro:,}".replace(",", ".")
    resultado = (
        f"R$ {parte_inteira},{centavos:02d}" if simbolo else f"{parte_inteira},{centavos:02d}"
    )
    if negativo:
        resultado = f"-{resultado}"
    return {"valor": valor, "formatado": resultado}
