# TRACE: 008-alta-coesao-baixo-acoplamento | Tool nativa Tier 3: contagem palavras/chars/linhas (movida de deterministicas) | sha256:2626a74f
"""Tool nativa: contar_palavras - Conta palavras, caracteres e linhas de um texto."""

from __future__ import annotations

from pydantic import BaseModel, Field
from ferramentas.toolbus import registrar_tool


class ContarPalavrasSchema(BaseModel):
    texto: str = Field(description="Texto para analisar")


@registrar_tool(
    nome="contar_palavras",
    descricao="Conta palavras, caracteres e linhas de um texto.",
    esquema=ContarPalavrasSchema,
    categoria="nativo",
)
def contar_palavras(texto: str, ctx: dict | None = None) -> dict:
    palavras = len(texto.split())
    caracteres = len(texto)
    caracteres_sem_espaco = len(texto.replace(" ", "").replace("\n", ""))
    linhas = len(texto.splitlines()) if texto else 0

    return {
        "palavras": palavras,
        "caracteres": caracteres,
        "caracteres_sem_espaco": caracteres_sem_espaco,
        "linhas": linhas,
    }
