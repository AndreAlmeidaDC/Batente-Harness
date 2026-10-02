# TRACE: 008-alta-coesao-baixo-acoplamento | Tool nativa Tier 1: consulta CEP ViaCEP | sha256:97d96323
"""Tool nativa: buscar_cep - Consulta endereço por CEP via ViaCEP (API pública)."""

from __future__ import annotations

import re
from pydantic import BaseModel, Field
from ferramentas.toolbus import registrar_tool


class BuscarCEP(BaseModel):
    cep: str = Field(description="CEP para consulta (8 dígitos)")


@registrar_tool(
    nome="buscar_cep",
    descricao="Consulta endereço por CEP via ViaCEP (API pública).",
    esquema=BuscarCEP,
    categoria="nativo",
)
def buscar_cep(cep: str, ctx: dict | None = None) -> dict:
    import httpx

    cep_nums = re.sub(r"\D", "", cep)
    if len(cep_nums) != 8:
        return {"cep": cep, "erro": "CEP deve ter 8 dígitos"}
    try:
        resp = httpx.get(f"https://viacep.com.br/ws/{cep_nums}/json/", timeout=5)
        resp.raise_for_status()
        dados = resp.json()
        if dados.get("erro"):
            return {"cep": cep, "erro": "CEP não encontrado"}
        return {
            "cep": dados.get("cep", cep),
            "logradouro": dados.get("logradouro", ""),
            "complemento": dados.get("complemento", ""),
            "bairro": dados.get("bairro", ""),
            "cidade": dados.get("localidade", ""),
            "uf": dados.get("uf", ""),
            "ibge": dados.get("ibge", ""),
        }
    except Exception as e:
        return {"cep": cep, "erro": f"Falha na consulta: {e}"}
