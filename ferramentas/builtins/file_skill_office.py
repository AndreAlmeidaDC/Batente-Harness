# TRACE: 008-alta-coesao-baixo-acoplamento | Tool built-in: file_skill_office - sandbox files | sha256:2b9f01b7
"""Tool built-in: file_skill_office - Cria ou edita arquivos na sandbox do tenant."""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, Field

from ferramentas.toolbus import registrar_tool


class FileSkillOfficeSchema(BaseModel):
    acao: str = Field(description="'criar' ou 'editar' o arquivo")
    caminho: str = Field(
        description="Caminho relativo dentro da sandbox (ex.: relatorios/vendas.txt)"
    )
    conteudo: str = Field(default="", description="Conteúdo do arquivo")


@registrar_tool(
    nome="file_skill_office",
    descricao="Cria ou edita arquivos (texto, planilha, documento) dentro da sandbox segura do tenant.",
    esquema=FileSkillOfficeSchema,
    categoria="builtin",
    requer_aprovacao=False,
)
def file_skill_office(acao: str, caminho: str, conteudo: str = "", ctx: dict | None = None):
    from django.conf import settings

    raiz = Path(settings.BASE_DIR) / "data" / "sandbox" / str(ctx.get("tenant_id", "anon"))
    alvo = (raiz / caminho).resolve()
    if not str(alvo).startswith(str(raiz.resolve())):
        return {"erro": "Caminho fora da sandbox permitida."}
    alvo.parent.mkdir(parents=True, exist_ok=True)
    if acao == "criar" and alvo.exists():
        return {"erro": "Arquivo já existe; use acao='editar'."}
    alvo.write_text(conteudo or "", encoding="utf-8")
    return {"acao": acao, "caminho": str(alvo.relative_to(raiz)), "bytes": len(conteudo or "")}
