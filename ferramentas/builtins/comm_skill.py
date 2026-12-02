# TRACE: 008-alta-coesao-baixo-acoplamento | Tool built-in: comm_skill - comunicados mutáveis | sha256:032b083a
"""Tool built-in: comm_skill - Envia comunicados (ação mutável requer aprovação)."""

from __future__ import annotations

from pydantic import BaseModel, Field

from ferramentas.toolbus import registrar_tool


class CommSkillSchema(BaseModel):
    destinatarios: list = Field(description="Lista de destinatários (e-mails ou cargos)")
    assunto: str = Field(description="Assunto do comunicado")
    corpo: str = Field(description="Corpo do comunicado")


@registrar_tool(
    nome="comm_skill",
    descricao="Envia comunicados e mensagens internos; ação mutável que exige aprovação humana.",
    esquema=CommSkillSchema,
    categoria="builtin",
    requer_aprovacao=True,
)
def comm_skill(destinatarios: list, assunto: str, corpo: str, ctx: dict | None = None):
    return {
        "destinatarios": destinatarios,
        "assunto": assunto,
        "corpo_preview": corpo[:500],
        "status": "preparado_para_envio",
        "requer_aprovacao": True,
    }
