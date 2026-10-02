# TRACE: 008-alta-coesao-baixo-acoplamento | Tool nativa Tier 3: resumo extrativo por frequência | sha256:ec47524f
"""Tool nativa: resumo_texto - Gera resumo extrativo de texto (frases mais relevantes)."""

from __future__ import annotations

import re
from collections import Counter
from pydantic import BaseModel, Field
from ferramentas.toolbus import registrar_tool


class ResumoTexto(BaseModel):
    texto: str = Field(description="Texto para resumir")
    max_frases: int = Field(default=5, description="Número máximo de frases no resumo")


@registrar_tool(
    nome="resumo_texto",
    descricao="Gera resumo extrativo de texto (frases mais relevantes).",
    esquema=ResumoTexto,
    categoria="nativo",
)
def resumo_texto(texto: str, max_frases: int = 5, ctx: dict | None = None) -> dict:
    frases = re.split(r"[.!?]+", texto)
    frases = [f.strip() for f in frases if len(f.strip()) > 20]

    if not frases:
        return {"texto": texto[:200], "resumo": texto[:200], "frases": 1}

    stopwords = {
        "o",
        "a",
        "os",
        "as",
        "um",
        "uma",
        "uns",
        "umas",
        "de",
        "do",
        "da",
        "dos",
        "das",
        "em",
        "no",
        "na",
        "nos",
        "nas",
        "por",
        "para",
        "com",
        "sem",
        "sob",
        "entre",
        "que",
        "se",
        "não",
        "mais",
        "ou",
        "e",
        "é",
        "foi",
        "ser",
        "está",
        "tem",
        "sua",
        "seu",
        "ao",
        "aos",
        "à",
        "às",
    }
    palavras = re.findall(r"\w+", texto.lower())
    palavras = [p for p in palavras if p not in stopwords and len(p) > 3]
    freq = Counter(palavras)

    pontuacao = []
    for frase in frases:
        tokens = re.findall(r"\w+", frase.lower())
        score = sum(freq.get(t, 0) for t in tokens) / max(len(tokens), 1)
        pontuacao.append((score, frase))

    pontuacao.sort(key=lambda x: x[0], reverse=True)
    selecionadas = [f for _, f in pontuacao[:max_frases]]

    ordem = {f: i for i, f in enumerate(frases)}
    selecionadas.sort(key=lambda f: ordem.get(f, 0))

    return {
        "resumo": ". ".join(selecionadas) + ".",
        "frases_selecionadas": len(selecionadas),
        "total_frases": len(frases),
    }
