# TRACE: 008-alta-coesao-baixo-acoplamento | Tool nativa Tier 2: cálculo dias úteis com feriados BR | sha256:b7196f28
"""Tool nativa: calcular_dias_uteis - Calcula dias úteis entre duas datas (considera feriados fixos BR)."""

from __future__ import annotations

import re
from datetime import datetime, timedelta
from pydantic import BaseModel, Field
from ferramentas.toolbus import registrar_tool


_FERIADOS_BR = {
    (1, 1),
    (4, 21),
    (5, 1),
    (6, 12),
    (9, 7),
    (11, 2),
    (11, 15),
    (12, 25),
}


def _eh_feriado(dt: datetime) -> bool:
    return (dt.month, dt.day) in _FERIADOS_BR


def _eh_util(dt: datetime) -> bool:
    return dt.weekday() < 5 and not _eh_feriado(dt)


class CalcularDiasUteis(BaseModel):
    data_inicio: str = Field(description="Data inicial (DD/MM/AAAA ou AAAA-MM-DD)")
    data_fim: str = Field(description="Data final (DD/MM/AAAA ou AAAA-MM-DD)")


@registrar_tool(
    nome="calcular_dias_uteis",
    descricao="Calcula dias úteis entre duas datas (considera feriados fixos BR).",
    esquema=CalcularDiasUteis,
    categoria="nativo",
)
def calcular_dias_uteis(data_inicio: str, data_fim: str, ctx: dict | None = None) -> dict:
    def _parse(s: str) -> datetime:
        s = s.strip()
        if re.match(r"\d{2}/\d{2}/\d{4}$", s):
            return datetime.strptime(s, "%d/%m/%Y")
        if re.match(r"\d{4}-\d{2}-\d{2}$", s):
            return datetime.strptime(s, "%Y-%m-%d")
        raise ValueError(f"Formato inválido: {s}")

    try:
        dt_inicio = _parse(data_inicio)
        dt_fim = _parse(data_fim)
    except ValueError as e:
        return {"erro": str(e)}

    if dt_fim < dt_inicio:
        return {"erro": "Data final deve ser posterior à data inicial"}

    dias_uteis = 0
    dias_totais = (dt_fim - dt_inicio).days
    atual = dt_inicio
    while atual <= dt_fim:
        if _eh_util(atual):
            dias_uteis += 1
        atual += timedelta(days=1)

    return {
        "data_inicio": data_inicio,
        "data_fim": data_fim,
        "dias_totais": dias_totais,
        "dias_uteis": dias_uteis,
        "dias_ferias": dias_totais - dias_uteis,
    }
