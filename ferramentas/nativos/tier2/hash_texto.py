# TRACE: 008-alta-coesao-baixo-acoplamento | Tool nativa Tier 2: hash MD5/SHA1/SHA256 de texto | sha256:589219d2
"""Tool nativa: hash_texto - Gera hash MD5, SHA1 ou SHA256 de um texto."""

from __future__ import annotations

import hashlib
from pydantic import BaseModel, Field
from ferramentas.toolbus import registrar_tool


class HashTexto(BaseModel):
    texto: str = Field(description="Texto para gerar hash")
    algoritmo: str = Field(default="sha256", description="md5, sha1, sha256")


@registrar_tool(
    nome="hash_texto",
    descricao="Gera hash MD5, SHA1 ou SHA256 de um texto.",
    esquema=HashTexto,
    categoria="nativo",
)
def hash_texto(texto: str, algoritmo: str = "sha256", ctx: dict | None = None) -> dict:
    algoritmos = {"md5": hashlib.md5, "sha1": hashlib.sha1, "sha256": hashlib.sha256}
    func = algoritmos.get(algoritmo)
    if not func:
        return {"erro": f"Algoritmo '{algoritmo}' não suportado. Use: md5, sha1, sha256"}
    h = func(texto.encode("utf-8")).hexdigest()
    return {"texto": texto[:100], "algoritmo": algoritmo, "hash": h}
