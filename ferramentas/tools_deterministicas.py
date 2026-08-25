"""Ferramentas determinísticas do ToolBus.

Tools de uso comum que não dependem de APIs externas: data/hora,
cálculos, formatação de texto, etc. Registradas via @registrar_tool.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone

from pydantic import BaseModel, Field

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
        resultado = eval(expressao, {"__builtins__": {}}, {})
        return {"expressao": expressao, "resultado": resultado}
    except Exception as e:
        return {"erro": f"Erro ao calcular: {e}"}


# ---------------------------------------------------------------------------
# formatar_texto — formatação de strings
# ---------------------------------------------------------------------------


class FormatarTextoSchema(BaseModel):
    texto: str = Field(description="Texto para formatar")
    operacao: str = Field(
        description="Operacao: uppercase, lowercase, title, strip, capitalizar, reverso"
    )


@registrar_tool(
    nome="formatar_texto",
    descricao="Formata texto com operacoes comuns: uppercase, lowercase, title, strip, capitalizar, reverso.",
    esquema=FormatarTextoSchema,
    categoria="builtin",
    requer_aprovacao=False,
)
def formatar_texto(texto: str, operacao: str, ctx: dict | None = None) -> dict:
    ops = {
        "uppercase": lambda t: t.upper(),
        "lowercase": lambda t: t.lower(),
        "title": lambda t: t.title(),
        "strip": lambda t: t.strip(),
        "capitalizar": lambda t: t.capitalize(),
        "reverso": lambda t: t[::-1],
    }

    func = ops.get(operacao.lower())
    if not func:
        return {"erro": f"Operacao '{operacao}' nao existe. Opcoes: {', '.join(ops.keys())}"}

    return {"texto_original": texto, "operacao": operacao, "resultado": func(texto)}


# ---------------------------------------------------------------------------
# contar_palavras — contagem de palavras/caracteres
# ---------------------------------------------------------------------------


class ContarPalavrasSchema(BaseModel):
    texto: str = Field(description="Texto para analisar")


@registrar_tool(
    nome="contar_palavras",
    descricao="Conta palavras, caracteres e linhas de um texto.",
    esquema=ContarPalavrasSchema,
    categoria="builtin",
    requer_aprovacao=False,
)
def contar_palavras(texto: str, ctx: dict | None = None) -> dict:
    palavras = len(texto.split())
    caracteres = len(texto)
    caracteres_sem_espaco = len(texto.replace(" ", "").replace("\n", ""))
    linhas = len(texto.splitlines()) if texto else 0

    return {
        "palavras": palavras,
        "caracteres": caracteres,
        "caracteres_sem_espaco": caracteres_sem_espaco,
        "linhas": linhas,
    }


# ---------------------------------------------------------------------------
# extrair_regex — extração de padrões com regex
# ---------------------------------------------------------------------------


class ExtrairRegexSchema(BaseModel):
    texto: str = Field(description="Texto para buscar")
    padrao: str = Field(description="Expressao regular (regex) para buscar")


@registrar_tool(
    nome="extrair_regex",
    descricao="Extrai trechos de texto usando expressao regular (regex).",
    esquema=ExtrairRegexSchema,
    categoria="builtin",
    requer_aprovacao=False,
)
def extrair_regex(texto: str, padrao: str, ctx: dict | None = None) -> dict:
    try:
        matches = re.findall(padrao, texto, re.IGNORECASE)
        return {"padrao": padrao, "resultados": matches, "total": len(matches)}
    except re.error as e:
        return {"erro": f"Regex invalida: {e}"}


# ---------------------------------------------------------------------------
# truncar_texto — truncamento inteligente
# ---------------------------------------------------------------------------


class TruncarTextoSchema(BaseModel):
    texto: str = Field(description="Texto para truncar")
    maximo: int = Field(default=200, description="Numero maximo de caracteres")
    sufixo: str = Field(default="...", description="Sufixo ao truncar")


@registrar_tool(
    nome="truncar_texto",
    descricao="Trunca texto em um numero maximo de caracteres, preservando palavras inteiras.",
    esquema=TruncarTextoSchema,
    categoria="builtin",
    requer_aprovacao=False,
)
def truncar_texto(
    texto: str, maximo: int = 200, sufixo: str = "...", ctx: dict | None = None
) -> dict:
    if len(texto) <= maximo:
        return {"texto": texto, "truncado": False}

    truncado = texto[: maximo - len(sufixo)]
    ultimo_espaco = truncado.rfind(" ")
    if ultimo_espaco > 0:
        truncado = truncado[:ultimo_espaco]

    return {"texto": truncado + sufixo, "truncado": True, "original_tamanho": len(texto)}
