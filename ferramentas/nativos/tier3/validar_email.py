# TRACE: 008-alta-coesao-baixo-acoplamento | Tool nativa Tier 3: validação email + verificação MX | sha256:a92b91c7
"""Tool nativa: validar_email - Valida formato de email e verifica existência de registro MX."""

from __future__ import annotations

import re
from pydantic import BaseModel, Field
from ferramentas.toolbus import registrar_tool


class ValidarEmail(BaseModel):
    email: str = Field(description="Endereço de email para validar")


@registrar_tool(
    nome="validar_email",
    descricao="Valida formato de email e verifica existência de registro MX.",
    esquema=ValidarEmail,
    categoria="nativo",
)
def validar_email(email: str, ctx: dict | None = None) -> dict:
    padrao = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
    formato_valido = bool(re.match(padrao, email))

    if not formato_valido:
        return {"email": email, "formato_valido": False, "mx_existe": False}

    dominio = email.split("@")[1]
    try:
        import dns.resolver

        registros = dns.resolver.resolve(dominio, "MX")
        mx_existe = len(registros) > 0
    except Exception:
        mx_existe = None

    return {"email": email, "formato_valido": True, "mx_existe": mx_existe}
