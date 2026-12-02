# TRACE: 008-alta-coesao-baixo-acoplamento | Tool built-in: supervisao_departamento - métricas operacionais | sha256:8f195a4d
"""Tool built-in: supervisao_departamento - Consulta métricas do departamento."""

from __future__ import annotations

from pydantic import BaseModel, Field

from ferramentas.toolbus import registrar_tool


class SupervisaoSchema(BaseModel):
    metrica: str = Field(description="Métrica: sessoes, custos, aprovacoes ou agentes")


@registrar_tool(
    nome="supervisao_departamento",
    descricao="Consulta métricas operacionais do departamento (sessões, custos, aprovações, agentes).",
    esquema=SupervisaoSchema,
    categoria="supervisao",
    requer_aprovacao=False,
)
def supervisao_departamento(metrica: str, ctx: dict | None = None):
    department_id = ctx.get("department_id")
    if not department_id:
        return {"erro": "Contexto sem departamento; métricas de supervisão indisponíveis."}
    from ferramentas.supervisao import consultar

    return consultar(department_id=department_id, metrica=metrica.lower())
