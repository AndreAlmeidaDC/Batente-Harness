# TRACE: 008-alta-coesao-baixo-acoplamento | Tool nativa Tier 1: formatação CPF/CNPJ padrão BR | sha256:2b446f20
"""Tool nativa: formatar_cpf_cnpj - Formata CPF (XXX.XXX.XXX-XX) ou CNPJ (XX.XXX.XXX/XXXX-XX)."""

from __future__ import annotations

import re
from pydantic import BaseModel, Field
from ferramentas.toolbus import registrar_tool


def _limpar_documento(doc: str) -> str:
    return re.sub(r"[^\d]", "", doc)


class FormatarDocumentoBR(BaseModel):
    documento: str = Field(description="CPF ou CNPJ para formatação")


@registrar_tool(
    nome="formatar_cpf_cnpj",
    descricao="Formata CPF (XXX.XXX.XXX-XX) ou CNPJ (XX.XXX.XXX/XXXX-XX).",
    esquema=FormatarDocumentoBR,
    categoria="nativo",
)
def formatar_cpf_cnpj(documento: str, ctx: dict | None = None) -> dict:
    doc = _limpar_documento(documento)
    if len(doc) == 11:
        fmt = f"{doc[:3]}.{doc[3:6]}.{doc[6:9]}-{doc[9:]}"
        return {"original": documento, "formatado": fmt, "tipo": "CPF"}
    if len(doc) == 14:
        fmt = f"{doc[:2]}.{doc[2:5]}.{doc[5:8]}/{doc[8:12]}-{doc[12:]}"
        return {"original": documento, "formatado": fmt, "tipo": "CNPJ"}
    return {"original": documento, "formatado": documento, "tipo": "desconhecido"}
