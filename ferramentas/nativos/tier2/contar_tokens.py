# TRACE: 008-alta-coesao-baixo-acoplamento | Tool nativa Tier 2: estimativa tokens para gestão contexto LLM | sha256:33c88280
"""Tool nativa: contar_tokens - Estima contagem de tokens para gestão de contexto LLM."""

from __future__ import annotations

from pydantic import BaseModel, Field
from ferramentas.toolbus import registrar_tool


class ContarTokens(BaseModel):
    texto: str = Field(description="Texto para contar tokens")


@registrar_tool(
    nome="contar_tokens",
    descricao="Estima contagem de tokens para gestão de contexto LLM.",
    esquema=ContarTokens,
    categoria="nativo",
)
def contar_tokens(texto: str, ctx: dict | None = None) -> dict:
    try:
        import tiktoken

        enc = tiktoken.get_encoding("cl100k_base")
        tokens = len(enc.encode(texto))
    except ImportError:
        tokens = len(texto) // 4
    return {"chars": len(texto), "tokens_estimados": tokens}
