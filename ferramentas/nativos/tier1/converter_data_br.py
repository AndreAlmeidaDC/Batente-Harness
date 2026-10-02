# TRACE: 008-alta-coesao-baixo-acoplamento | Tool nativa Tier 1: conversão data BR ↔ ISO | sha256:0d804e6d
"""Tool nativa: converter_data_br - Converte entre formato brasileiro (DD/MM/AAAA) e ISO (AAAA-MM-DD)."""

from __future__ import annotations

import re
from datetime import datetime
from pydantic import BaseModel, Field
from ferramentas.toolbus import registrar_tool


class ConverterDataBR(BaseModel):
    data: str = Field(description="Data (DD/MM/AAAA ou AAAA-MM-DD)")
    formato_saida: str = Field(default="auto", description="iso, br ou auto")


@registrar_tool(
    nome="converter_data_br",
    descricao="Converte entre formato brasileiro (DD/MM/AAAA) e ISO (AAAA-MM-DD).",
    esquema=ConverterDataBR,
    categoria="nativo",
)
def converter_data_br(data: str, formato_saida: str = "auto", ctx: dict | None = None) -> dict:
    data = data.strip()
    if re.match(r"\d{2}/\d{2}/\d{4}$", data):
        dt = datetime.strptime(data, "%d/%m/%Y")
        formato_detectado = "br"
    elif re.match(r"\d{4}-\d{2}-\d{2}$", data):
        dt = datetime.strptime(data, "%Y-%m-%d")
        formato_detectado = "iso"
    else:
        return {"entrada": data, "erro": "Formato não reconhecido. Use DD/MM/AAAA ou AAAA-MM-DD."}

    iso = dt.strftime("%Y-%m-%d")
    br = dt.strftime("%d/%m/%Y")

    if formato_saida == "auto":
        saida = br if formato_detectado == "iso" else iso
    elif formato_saida == "iso":
        saida = iso
    else:
        saida = br

    return {"entrada": data, "formato_detectado": formato_detectado, "convertido": saida}
