# TRACE: 008-alta-coesao-baixo-acoplamento | Tool nativa Tier 3: formatação strings (movida de deterministicas) | sha256:2c06f780
"""Tool nativa: formatar_texto - Formata texto com operações comuns: uppercase, lowercase, title, strip, capitalizar, reverso."""

from __future__ import annotations

from pydantic import BaseModel, Field
from ferramentas.toolbus import registrar_tool


class FormatarTextoSchema(BaseModel):
    texto: str = Field(description="Texto para formatar")
    operacao: str = Field(
        description="Operação: uppercase, lowercase, title, strip, capitalizar, reverso"
    )


@registrar_tool(
    nome="formatar_texto",
    descricao="Formata texto com operações comuns: uppercase, lowercase, title, strip, capitalizar, reverso.",
    esquema=FormatarTextoSchema,
    categoria="nativo",
)
def formatar_texto(texto: str, operacao: str, ctx: dict | None = None) -> dict:
    ops = {
        "uppercase": lambda t: t.upper(),
        "lowercase": lambda t: t.lower(),
        "title": lambda t: t.title(),
        "strip": lambda t: t.strip(),
        "capitalizar": lambda t: t.capitalize(),
        "reverso": lambda t: t[::-1],
    }

    func = ops.get(operacao.lower())
    if not func:
        return {"erro": f"Operação '{operacao}' não existe. Opções: {', '.join(ops.keys())}"}

    return {"texto_original": texto, "operacao": operacao, "resultado": func(texto)}
