# TRACE: 008-alta-coesao-baixo-acoplamento | Padrões regex para detecção de tipos de dados, PII e formatos. | sha256:1769027a
"""Padrões regex para detecção de tipos de dados, PII e formatos.

Usado pelos módulos profiler, cleaner e anonymizer.
"""

from __future__ import annotations

import re

# ── PII (Dados Pessoais) ─────────────────────────────────────────────

CPF_SEM_MASCARA = re.compile(r"(?<!\d)(\d{11})(?!\d)")
CPF_COM_MASCARA = re.compile(r"(?<!\d)(\d{3}\.\d{3}\.\d{3}-\d{2})(?!\d)")
CPF_QUALQUER = re.compile(r"(?<!\d)(\d{3}\.?\d{3}\.?\d{3}-?\d{2})(?!\d)")

CNPJ = re.compile(r"(?<!\d)(\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2})(?!\d)")

EMAIL = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")

TELEFONE_BR = re.compile(
    r"(?<!\d)(\(\d{2}\)\s?\d{4,5}-?\d{4}|\d{2}\s?\d{4,5}-?\d{4}|\d{10,11})(?!\d)"
)

CEP = re.compile(r"(?<!\d)(\d{2}\.?\d{3}-?\d{3})(?!\d)")

# ── Datas ────────────────────────────────────────────────────────────

DATA_ISO = re.compile(r"\d{4}[-/]\d{1,2}[-/]\d{1,2}")

DATA_BR = re.compile(r"\d{1,2}[-/]\d{1,2}[-/]\d{4}")

DATA_MES_ANO = re.compile(
    r"(jan|fev|mar|abr|mai|jun|jul|ago|set|out|nov|dez)"
    r"[/\-\s]?\d{2,4}",
    re.IGNORECASE,
)

DATA_TRIMESTRE = re.compile(
    r"Q[1-4]\s*[/\-\s]?\d{2,4}",
    re.IGNORECASE,
)

# ── Números ──────────────────────────────────────────────────────────

NUMERO_BR = re.compile(r"^\s*-?\d{1,3}(\.\d{3})+,\d{1,4}\s*$")

NUMERO_US = re.compile(r"^\s*-?\d{1,3}(,\d{3})+\.\d{1,4}\s*$")

NUMERO_SIMPLES = re.compile(r"^\s*-?\d+([.,]\d+)?\s*$")

MOEDA = re.compile(r"(R\$|\$|€|£|USD|BRL|EUR)")

PORCENTAGEM = re.compile(r"[\d.,]+\s*%")

# ── Colunas de data conhecidas ───────────────────────────────────────

COLUNAS_TEMPORAIS = {
    "data",
    "date",
    "dt",
    "data_venda",
    "data_compra",
    "data_pedido",
    "data_pagamento",
    "data_vencimento",
    "data_criacao",
    "data_atualizacao",
    "mes",
    "month",
    "ano",
    "year",
    "trimestre",
    "quarter",
    "semana",
    "week",
    "dia",
    "day",
    "timestamp",
    "created_at",
    "updated_at",
}

# ── Colunas de valor conhecidas ──────────────────────────────────────

COLUNAS_VALOR = {
    "valor",
    "preco",
    "price",
    "total",
    "amount",
    "custo",
    "cost",
    "receita",
    "revenue",
    "faturamento",
    "pagamento",
    "payment",
    "frete",
    "desconto",
    "imposto",
    "tax",
    "fee",
    "rate",
}

# ── Colunas de identificador conhecidas ──────────────────────────────

COLUNAS_ID = {
    "id",
    "codigo",
    "code",
    "uuid",
    "chave",
    "key",
    "cliente_id",
    "customer_id",
    "usuario_id",
    "user_id",
    "produto_id",
    "product_id",
    "pedido_id",
    "order_id",
}

# ── Colunas de texto/categoria conhecidas ────────────────────────────

COLUNAS_CATEGORICAS = {
    "status",
    "tipo",
    "type",
    "categoria",
    "category",
    "estado",
    "state",
    "cidade",
    "city",
    "pais",
    "country",
    "regiao",
    "region",
    "canal",
    "channel",
    "origem",
    "source",
    "grupo",
    "group",
}


# ── Funções auxiliares ───────────────────────────────────────────────


def detectar_pii(texto: str) -> list[str]:
    """Detecta tipos de PII em um string.

    Returns:
        Lista de tipos detectados (ex: ["CPF", "EMAIL"]).
    """
    tipos = []
    texto_str = str(texto)
    cpf_encontrado = False

    if CPF_QUALQUER.search(texto_str):
        tipos.append("CPF")
        cpf_encontrado = True
    if CNPJ.search(texto_str):
        tipos.append("CNPJ")
    if EMAIL.search(texto_str):
        tipos.append("EMAIL")
    if not cpf_encontrado and TELEFONE_BR.search(texto_str):
        tipos.append("TELEFONE")
    if CEP.search(texto_str):
        tipos.append("CEP")
    return tipos


def eh_formato_br(valor: str) -> bool:
    """Verifica se o valor está em formato numérico brasileiro (1.234,56)."""
    return bool(NUMERO_BR.match(str(valor).strip()))


def eh_formato_us(valor: str) -> bool:
    """Verifica se o valor está em formato numérico americano (1,234.56)."""
    return bool(NUMERO_US.match(str(valor).strip()))


def eh_numero(valor: str) -> bool:
    """Verifica se o valor é numérico (qualquer formato)."""
    limpo = str(valor).strip()
    return bool(NUMERO_SIMPLES.match(limpo) or NUMERO_BR.match(limpo) or NUMERO_US.match(limpo))


def eh_data(valor: str) -> bool:
    """Verifica se o valor parece uma data."""
    s = str(valor).strip()
    return bool(DATA_ISO.match(s) or DATA_BR.match(s) or DATA_MES_ANO.match(s))


def eh_moeda(valor: str) -> bool:
    """Verifica se o valor contém símbolo de moeda."""
    return bool(MOEDA.search(str(valor)))


def eh_porcentagem(valor: str) -> bool:
    """Verifica se o valor é uma porcentagem."""
    return bool(PORCENTAGEM.match(str(valor).strip()))


def normalizar_coluna(nome: str) -> str:
    """Normaliza nome de coluna para comparação."""
    return nome.strip().lower().replace(" ", "_").replace("-", "_")
