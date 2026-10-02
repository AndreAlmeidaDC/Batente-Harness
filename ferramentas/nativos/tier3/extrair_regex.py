# TRACE: 008-alta-coesao-baixo-acoplamento | Tool nativa Tier 3: extração regex (movida de deterministicas) | sha256:a7e9ca27
"""Tool nativa: extrair_regex - Extrai trechos de texto usando expressão regular (regex)."""

from __future__ import annotations

import re
from pydantic import BaseModel, Field
from ferramentas.toolbus import registrar_tool


class ExtrairRegexSchema(BaseModel):
    texto: str = Field(description="Texto para buscar")
    padrao: str = Field(description="Expressão regular (regex) para buscar")


@registrar_tool(
    nome="extrair_regex",
    descricao="Extrai trechos de texto usando expressão regular (regex).",
    esquema=ExtrairRegexSchema,
    categoria="nativo",
)
def extrair_regex(texto: str, padrao: str, ctx: dict | None = None) -> dict:
    try:
        matches = re.findall(padrao, texto, re.IGNORECASE)
        return {"padrao": padrao, "resultados": matches, "total": len(matches)}
    except re.error as e:
        return {"erro": f"Regex inválida: {e}"}
