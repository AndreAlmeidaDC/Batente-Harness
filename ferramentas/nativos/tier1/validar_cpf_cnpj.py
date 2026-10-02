# TRACE: 008-alta-coesao-baixo-acoplamento | Tool nativa Tier 1: validação CPF/CNPJ por algoritmo | sha256:f2602b05
"""Tool nativa: validar_cpf_cnpj - Valida CPF ou CNPJ brasileiro por algoritmo."""

from __future__ import annotations

import re
from pydantic import BaseModel, Field
from ferramentas.toolbus import registrar_tool


def _limpar_documento(doc: str) -> str:
    return re.sub(r"[^\d]", "", doc)


def _validar_cpf(cpf: str) -> bool:
    if len(cpf) != 11 or cpf == cpf[0] * 11:
        return False
    soma = sum(int(cpf[i]) * (10 - i) for i in range(9))
    d1 = 0 if soma % 11 < 2 else 11 - (soma % 11)
    soma = sum(int(cpf[i]) * (11 - i) for i in range(10))
    d2 = 0 if soma % 11 < 2 else 11 - (soma % 11)
    return cpf[9] == str(d1) and cpf[10] == str(d2)


def _validar_cnpj(cnpj: str) -> bool:
    if len(cnpj) != 14 or cnpj == cnpj[0] * 14:
        return False
    pesos1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    pesos2 = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    soma = sum(int(cnpj[i]) * pesos1[i] for i in range(12))
    d1 = 0 if soma % 11 < 2 else 11 - (soma % 11)
    soma = sum(int(cnpj[i]) * pesos2[i] for i in range(13))
    d2 = 0 if soma % 11 < 2 else 11 - (soma % 11)
    return cnpj[12] == str(d1) and cnpj[13] == str(d2)


class ValidarDocumentoBR(BaseModel):
    documento: str = Field(description="CPF ou CNPJ (com ou sem pontuação)")


@registrar_tool(
    nome="validar_cpf_cnpj",
    descricao="Valida CPF ou CNPJ brasileiro por algoritmo.",
    esquema=ValidarDocumentoBR,
    categoria="nativo",
)
def validar_cpf_cnpj(documento: str, ctx: dict | None = None) -> dict:
    doc = _limpar_documento(documento)
    if len(doc) == 11:
        return {"documento": documento, "tipo": "CPF", "valido": _validar_cpf(doc)}
    if len(doc) == 14:
        return {"documento": documento, "tipo": "CNPJ", "valido": _validar_cnpj(doc)}
    return {
        "documento": documento,
        "tipo": "desconhecido",
        "valido": False,
        "erro": "Tamanho inválido",
    }
