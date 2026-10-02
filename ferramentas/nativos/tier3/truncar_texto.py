# TRACE: 008-alta-coesao-baixo-acoplamento | Tool nativa Tier 3: truncamento inteligente (movida de deterministicas) | sha256:b688f1f8
"""Tool nativa: truncar_texto - Trunca texto em número máximo de caracteres, preservando palavras inteiras."""

from __future__ import annotations

from pydantic import BaseModel, Field
from ferramentas.toolbus import registrar_tool


class TruncarTextoSchema(BaseModel):
    texto: str = Field(description="Texto para truncar")
    maximo: int = Field(default=200, description="Número máximo de caracteres")
    sufixo: str = Field(default="...", description="Sufixo ao truncar")


@registrar_tool(
    nome="truncar_texto",
    descricao="Trunca texto em um número máximo de caracteres, preservando palavras inteiras.",
    esquema=TruncarTextoSchema,
    categoria="nativo",
)
def truncar_texto(
    texto: str, maximo: int = 200, sufixo: str = "...", ctx: dict | None = None
) -> dict:
    if len(texto) <= maximo:
        return {"texto": texto, "truncado": False}

    truncado = texto[: maximo - len(sufixo)]
    ultimo_espaco = truncado.rfind(" ")
    if ultimo_espaco > 0:
        truncado = truncado[:ultimo_espaco]

    return {"texto": truncado + sufixo, "truncado": True, "original_tamanho": len(texto)}
