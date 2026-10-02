# TRACE: 008-alta-coesao-baixo-acoplamento | Tools determinísticas: data/hora e cálculo (sempre ativas HARNESS_TOOLS) | sha256:d4e5f6a7
"""Ferramentas determinísticas do ToolBus — SEMPRE ativas (HARNESS_TOOLS).

Tools de uso comum que não dependem de APIs externas: data/hora, cálculos.
Registradas via @registrar_tool. Categoria: builtin.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone

from pydantic import BaseModel, Field

from ferramentas.avaliador_expressao import avaliar_expressao
from ferramentas.toolbus import registrar_tool


# ---------------------------------------------------------------------------
# data_hora_atual — retorna data/hora atual formatada
# ---------------------------------------------------------------------------


class DataHoraSchema(BaseModel):
    formato: str = Field(
        default="%d/%m/%Y %H:%M",
        description="Formato da data (strftime). Ex: %d/%m/%Y, %Y-%m-%d, %H:%M",
    )
    fuso_horario: str = Field(
        default="America/Sao_Paulo",
        description="Fuso horario IANA (padrao: America/Sao_Paulo)",
    )


@registrar_tool(
    nome="data_hora_atual",
    descricao="Retorna a data e hora atual formatada. Use para obter a data/hora do sistema.",
    esquema=DataHoraSchema,
    categoria="builtin",
    requer_aprovacao=False,
)
def data_hora_atual(
    formato: str = "%d/%m/%Y %H:%M",
    fuso_horario: str = "America/Sao_Paulo",
    ctx: dict | None = None,
) -> dict:
    try:
        from zoneinfo import ZoneInfo

        tz = ZoneInfo(fuso_horario)
        agora = datetime.now(tz)
    except Exception:
        agora = datetime.now(timezone.utc)

    try:
        resultado = agora.strftime(formato)
    except ValueError:
        resultado = agora.strftime("%d/%m/%Y %H:%M")

    return {
        "data_hora": resultado,
        "timestamp": int(agora.timestamp()),
        "fuso_horario": fuso_horario,
    }


# ---------------------------------------------------------------------------
# calcular — expressão matemática segura
# ---------------------------------------------------------------------------


class CalcularSchema(BaseModel):
    expressao: str = Field(
        description="Expressao matematica para avaliar. Ex: 2 + 2, 15 * 3.7, 100 / 4"
    )


@registrar_tool(
    nome="calcular",
    descricao="Calcula uma expressao matematica. Use para operacoes aritmeticas.",
    esquema=CalcularSchema,
    categoria="builtin",
    requer_aprovacao=False,
)
def calcular(expressao: str, ctx: dict | None = None) -> dict:
    permitido = re.compile(r"^[\d\s\+\-\*\/\.\(\)%]+$")
    if not permitido.match(expressao.strip()):
        return {"erro": "Expressao contem caracteres nao permitidos."}

    try:
        resultado = avaliar_expressao(expressao.strip())
        return {"expressao": expressao, "resultado": resultado}
    except Exception as e:
        return {"erro": f"Erro ao calcular: {e}"}
