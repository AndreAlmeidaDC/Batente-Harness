# TRACE: 008-alta-coesao-baixo-acoplamento | Tool nativa Tier 1: validação chave NF-e módulo 11 | sha256:1253e2c2
"""Tool nativa: validar_chave_nfe - Valida chave de acesso NF-e/NFC-e/NFSE com módulo 11."""

from __future__ import annotations

import re
from pydantic import BaseModel, Field
from ferramentas.toolbus import registrar_tool


class ValidarChaveNFe(BaseModel):
    chave: str = Field(description="Chave de acesso NF-e (44 dígitos)")


@registrar_tool(
    nome="validar_chave_nfe",
    descricao="Valida chave de acesso NF-e/NFC-e/NFSE com módulo 11.",
    esquema=ValidarChaveNFe,
    categoria="nativo",
)
def validar_chave_nfe(chave: str, ctx: dict | None = None) -> dict:
    numeros = re.sub(r"\D", "", chave)
    if len(numeros) != 44:
        return {
            "chave": chave,
            "valida": False,
            "erro": f"Deve ter 44 dígitos (encontrado {len(numeros)})",
        }

    soma = 0
    peso = 2
    for i in range(42, -1, -1):
        soma += int(numeros[i]) * peso
        peso = 9 if peso == 2 else peso + 1
    resto = soma % 11
    digito_esperado = 0 if resto < 2 else 11 - resto
    valida = int(numeros[43]) == digito_esperado

    resultado = {"chave": chave, "numeros": numeros, "valida": valida}
    if valida:
        resultado["cuf"] = numeros[:2]
        resultado["aamm"] = numeros[2:6]
        resultado["cnpj"] = numeros[6:20]
        resultado["modelo"] = numeros[20:22]
        resultado["serie"] = numeros[22:25]
        resultado["numero"] = numeros[25:34]
        resultado["tpemis"] = numeros[34]
        resultado["nprot"] = numeros[35:43]
    return resultado
