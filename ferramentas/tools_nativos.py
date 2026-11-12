# TRACE: 008-alta-coesao-baixo-acoplamento | 30 tools nativas (3 tiers) | sha256:ed8b8719
"""Ferramentas nativas do ToolBus — biblioteca pronta para agentes.

Tools organizadas em 3 tiers por complexidade. Todas são auto-contidas,
sem necessidade de API keys externas (exceto buscar_cep que usa ViaCEP público).

Cada tool é um decorator ``@registrar_tool`` que publica no ToolBus global.
"""

from __future__ import annotations

import hashlib
import json
import re
import uuid
from datetime import datetime, timedelta
from pathlib import Path

from pydantic import BaseModel, Field

from ferramentas.caminhos import com_caminhos
from ferramentas.toolbus import registrar_tool


# ══════════════════════════════════════════════════════════════════════════════
# HELPERS
# ══════════════════════════════════════════════════════════════════════════════


def _limpar_documento(doc: str) -> str:
    return re.sub(r"[^\d]", "", doc)


def _parsear_paginas(especificacao: str, total: int) -> list[int]:
    if especificacao == "todas":
        return list(range(total))
    paginas = set()
    for parte in especificacao.split(","):
        parte = parte.strip()
        if "-" in parte:
            inicio, fim = parte.split("-", 1)
            paginas.update(range(int(inicio) - 1, min(int(fim), total)))
        else:
            idx = int(parte) - 1
            if 0 <= idx < total:
                paginas.add(idx)
    return sorted(paginas)


# ══════════════════════════════════════════════════════════════════════════════
# TIER 1 — Alto valor, baixa complexidade
# ══════════════════════════════════════════════════════════════════════════════


# ── validar_cpf_cnpj ────────────────────────────────────────────────────────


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


# ── formatar_cpf_cnpj ──────────────────────────────────────────────────────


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


# ── formatar_moeda_br ──────────────────────────────────────────────────────


class FormatarMoedaBR(BaseModel):
    valor: float = Field(description="Valor numérico")
    simbolo: bool = Field(default=True, description="Incluir símbolo R$")


@registrar_tool(
    nome="formatar_moeda_br",
    descricao="Formata valor como moeda brasileira (R$ 1.234,56).",
    esquema=FormatarMoedaBR,
    categoria="nativo",
)
def formatar_moeda_br(valor: float, simbolo: bool = True, ctx: dict | None = None) -> dict:
    negativo = valor < 0
    v = abs(valor)
    inteiro = int(v)
    centavos = int(round((v - inteiro) * 100))
    parte_inteira = f"{inteiro:,}".replace(",", ".")
    resultado = (
        f"R$ {parte_inteira},{centavos:02d}" if simbolo else f"{parte_inteira},{centavos:02d}"
    )
    if negativo:
        resultado = f"-{resultado}"
    return {"valor": valor, "formatado": resultado}


# ── converter_data_br ──────────────────────────────────────────────────────


class ConverterDataBR(BaseModel):
    data: str = Field(description="Data (DD/MM/AAAA ou AAAA-MM-DD)")
    formato_saida: str = Field(default="auto", description="iso, br ou auto")


@registrar_tool(
    nome="converter_data_br",
    descricao="Converte entre formato brasileiro (DD/MM/AAAA) e ISO (AAAA-MM-DD).",
    esquema=ConverterDataBR,
    categoria="nativo",
)
def converter_data_br(data: str, formato_saida: str = "auto", ctx: dict | None = None) -> dict:
    data = data.strip()
    if re.match(r"\d{2}/\d{2}/\d{4}$", data):
        dt = datetime.strptime(data, "%d/%m/%Y")
        formato_detectado = "br"
    elif re.match(r"\d{4}-\d{2}-\d{2}$", data):
        dt = datetime.strptime(data, "%Y-%m-%d")
        formato_detectado = "iso"
    else:
        return {"entrada": data, "erro": "Formato não reconhecido. Use DD/MM/AAAA ou AAAA-MM-DD."}

    iso = dt.strftime("%Y-%m-%d")
    br = dt.strftime("%d/%m/%Y")

    if formato_saida == "auto":
        saida = br if formato_detectado == "iso" else iso
    elif formato_saida == "iso":
        saida = iso
    else:
        saida = br

    return {"entrada": data, "formato_detectado": formato_detectado, "convertido": saida}


# ── validar_chave_nfe ─────────────────────────────────────────────────────


class ValidarChaveNFe(BaseModel):
    chave: str = Field(description="Chave de acesso NF-e (44 dígitos)")


@registrar_tool(
    nome="validar_chave_nfe",
    descricao="Valida chave de acesso NF-e/NFC-e/NFSE com módulo 11.",
    esquema=ValidarChaveNFe,
    categoria="nativo",
)
def validar_chave_nfe(chave: str, ctx: dict | None = None) -> dict:
    numeros = re.sub(r"\D", "", chave)
    if len(numeros) != 44:
        return {
            "chave": chave,
            "valida": False,
            "erro": f"Deve ter 44 dígitos (encontrado {len(numeros)})",
        }

    soma = 0
    peso = 2
    for i in range(42, -1, -1):
        soma += int(numeros[i]) * peso
        peso = 9 if peso == 2 else peso + 1
    resto = soma % 11
    digito_esperado = 0 if resto < 2 else 11 - resto
    valida = int(numeros[43]) == digito_esperado

    resultado = {"chave": chave, "numeros": numeros, "valida": valida}
    if valida:
        resultado["cuf"] = numeros[:2]
        resultado["aamm"] = numeros[2:6]
        resultado["cnpj"] = numeros[6:20]
        resultado["modelo"] = numeros[20:22]
        resultado["serie"] = numeros[22:25]
        resultado["numero"] = numeros[25:34]
        resultado["tpemis"] = numeros[34]
        resultado["nprot"] = numeros[35:43]
    return resultado


# ── buscar_cep ─────────────────────────────────────────────────────────────


class BuscarCEP(BaseModel):
    cep: str = Field(description="CEP para consulta (8 dígitos)")


@registrar_tool(
    nome="buscar_cep",
    descricao="Consulta endereço por CEP via ViaCEP (API pública).",
    esquema=BuscarCEP,
    categoria="nativo",
)
def buscar_cep(cep: str, ctx: dict | None = None) -> dict:
    import httpx

    cep_nums = re.sub(r"\D", "", cep)
    if len(cep_nums) != 8:
        return {"cep": cep, "erro": "CEP deve ter 8 dígitos"}
    try:
        resp = httpx.get(f"https://viacep.com.br/ws/{cep_nums}/json/", timeout=5)
        resp.raise_for_status()
        dados = resp.json()
        if dados.get("erro"):
            return {"cep": cep, "erro": "CEP não encontrado"}
        return {
            "cep": dados.get("cep", cep),
            "logradouro": dados.get("logradouro", ""),
            "complemento": dados.get("complemento", ""),
            "bairro": dados.get("bairro", ""),
            "cidade": dados.get("localidade", ""),
            "uf": dados.get("uf", ""),
            "ibge": dados.get("ibge", ""),
        }
    except Exception as e:
        return {"cep": cep, "erro": f"Falha na consulta: {e}"}


# ── ler_pdf ────────────────────────────────────────────────────────────────


class LerPDF(BaseModel):
    caminho: str = Field(description="Caminho do arquivo PDF")
    paginas: str = Field(default="todas", description="todas, 1, 1-3, 1,3,5")
    max_chars: int = Field(default=50000, description="Limite de caracteres")


@registrar_tool(
    nome="ler_pdf",
    descricao="Extrai texto de arquivos PDF com seleção de páginas.",
    esquema=LerPDF,
    categoria="nativo",
)
@com_caminhos("caminho")
def ler_pdf(
    caminho: str, paginas: str = "todas", max_chars: int = 50000, ctx: dict | None = None
) -> dict:
    try:
        import pymupdf
    except ImportError:
        return {"erro": "pymupdf não instalado"}
    try:
        doc = pymupdf.open(caminho)
    except Exception as e:
        return {"erro": f"Não foi possível abrir o PDF: {e}"}

    total = len(doc)
    indices = _parsear_paginas(paginas, total)
    texto_parts = []
    chars_total = 0

    for idx in indices:
        if idx >= total:
            continue
        pagina_texto = doc[idx].get_text()
        if chars_total + len(pagina_texto) > max_chars:
            texto_parts.append(pagina_texto[: max_chars - chars_total])
            break
        texto_parts.append(pagina_texto)
        chars_total += len(pagina_texto)

    doc.close()
    return {
        "arquivo": caminho,
        "total_paginas": total,
        "paginas_extraidas": len(indices),
        "texto": "".join(texto_parts),
        "chars_total": chars_total,
    }


# ── ler_excel ─────────────────────────────────────────────────────────────


class LerExcel(BaseModel):
    caminho: str = Field(description="Caminho .xlsx, .xls ou .csv")
    aba: str = Field(default="", description="Nome da aba (vazio = primeira)")
    limite: int = Field(default=1000, description="Limite de linhas")


@registrar_tool(
    nome="ler_excel",
    descricao="Lê planilhas Excel ou CSV e retorna dados estruturados.",
    esquema=LerExcel,
    categoria="nativo",
)
@com_caminhos("caminho")
def ler_excel(caminho: str, aba: str = "", limite: int = 1000, ctx: dict | None = None) -> dict:
    import pandas as pd

    ext = Path(caminho).suffix.lower()
    try:
        if ext == ".csv":
            df = pd.read_csv(caminho, nrows=limite)
        elif ext in (".xlsx", ".xls"):
            df = pd.read_excel(caminho, sheet_name=aba or 0, nrows=limite)
        else:
            return {"erro": f"Formato não suportado: {ext}"}
        return {
            "arquivo": caminho,
            "colunas": df.columns.tolist(),
            "total_linhas": len(df),
            "dados": df.head(limite).to_dict(orient="records"),
        }
    except Exception as e:
        return {"erro": f"Erro ao ler: {e}"}


# ── gerar_excel ───────────────────────────────────────────────────────────


class GerarExcel(BaseModel):
    caminho: str = Field(description="Caminho de saída (.xlsx)")
    dados: list[dict] = Field(description="Lista de registros")
    nome_aba: str = Field(default="Dados", description="Nome da aba")


@registrar_tool(
    nome="gerar_excel",
    descricao="Cria planilha Excel (.xlsx) a partir de lista de registros.",
    esquema=GerarExcel,
    categoria="nativo",
)
@com_caminhos("caminho")
def gerar_excel(
    caminho: str, dados: list[dict], nome_aba: str = "Dados", ctx: dict | None = None
) -> dict:
    import pandas as pd

    try:
        df = pd.DataFrame(dados)
        df.to_excel(caminho, sheet_name=nome_aba, index=False, engine="openpyxl")
        return {"arquivo": caminho, "linhas": len(dados), "colunas": list(df.columns)}
    except Exception as e:
        return {"erro": f"Erro ao gerar: {e}"}


# ── converter_csv_excel ───────────────────────────────────────────────────


class ConverterCSVExcel(BaseModel):
    entrada: str = Field(description="Arquivo de entrada")
    saida: str = Field(description="Arquivo de saída")


@registrar_tool(
    nome="converter_csv_excel",
    descricao="Converte CSV para Excel ou Excel para CSV.",
    esquema=ConverterCSVExcel,
    categoria="nativo",
)
@com_caminhos("entrada", "saida")
def converter_csv_excel(entrada: str, saida: str, ctx: dict | None = None) -> dict:
    import pandas as pd

    ext_e = Path(entrada).suffix.lower()
    ext_s = Path(saida).suffix.lower()
    try:
        if ext_e == ".csv" and ext_s in (".xlsx", ".xls"):
            df = pd.read_csv(entrada)
            df.to_excel(saida, index=False, engine="openpyxl")
        elif ext_e in (".xlsx", ".xls") and ext_s == ".csv":
            df = pd.read_excel(entrada)
            df.to_csv(saida, index=False)
        else:
            return {"erro": "Use CSV→Excel ou Excel→CSV"}
        return {"entrada": entrada, "saida": saida, "linhas": len(df)}
    except Exception as e:
        return {"erro": f"Erro na conversão: {e}"}


# ══════════════════════════════════════════════════════════════════════════════
# TIER 2 — Alto valor, média complexidade
# ══════════════════════════════════════════════════════════════════════════════


# ── ler_pdf_tabelas ───────────────────────────────────────────────────────


class LerPDFTabelas(BaseModel):
    caminho: str = Field(description="Caminho do PDF")
    paginas: str = Field(default="todas", description="todas, 1, 1-3")


@registrar_tool(
    nome="ler_pdf_tabelas",
    descricao="Extrai tabelas de PDF como dados estruturados.",
    esquema=LerPDFTabelas,
    categoria="nativo",
)
@com_caminhos("caminho")
def ler_pdf_tabelas(caminho: str, paginas: str = "todas", ctx: dict | None = None) -> dict:
    try:
        import pymupdf
    except ImportError:
        return {"erro": "pymupdf não instalado"}
    try:
        doc = pymupdf.open(caminho)
    except Exception as e:
        return {"erro": f"Não foi possível abrir o PDF: {e}"}

    total = len(doc)
    indices = _parsear_paginas(paginas, total)
    tabelas = []

    for idx in indices:
        if idx >= total:
            continue
        pagina = doc[idx]
        for table in pagina.find_tables():
            df = table.to_pandas()
            tabelas.append(
                {
                    "pagina": idx + 1,
                    "colunas": df.columns.tolist(),
                    "dados": df.to_dict(orient="records"),
                }
            )

    doc.close()
    return {"arquivo": caminho, "tabelas_encontradas": len(tabelas), "tabelas": tabelas}


# ── gerar_pdf ─────────────────────────────────────────────────────────────


class GerarPDF(BaseModel):
    caminho: str = Field(description="Caminho de saída (.pdf)")
    titulo: str = Field(default="", description="Título do documento")
    conteudo: str = Field(description="Conteúdo em texto simples")


@registrar_tool(
    nome="gerar_pdf",
    descricao="Gera PDF a partir de texto simples.",
    esquema=GerarPDF,
    categoria="nativo",
)
@com_caminhos("caminho")
def gerar_pdf(caminho: str, titulo: str = "", conteudo: str = "", ctx: dict | None = None) -> dict:
    try:
        import pymupdf
    except ImportError:
        return {"erro": "pymupdf não instalado"}

    try:
        doc = pymupdf.open()
        pagina = doc.new_page(width=595, height=842)  # A4

        y = 72
        if titulo:
            titulo_rect = pymupdf.Rect(72, y, 523, y + 30)
            pagina.insert_textbox(titulo_rect, titulo, fontsize=16, fontname="helv", align=1)
            y += 40

        conteudo_rect = pymupdf.Rect(72, y, 523, 780)
        resultado = pagina.insert_textbox(conteudo_rect, conteudo, fontsize=11, fontname="helv")

        doc.save(caminho)
        doc.close()
        return {"arquivo": caminho, "paginas": 1}
    except Exception as e:
        return {"erro": f"Erro ao gerar PDF: {e}"}


# ── criar_grafico ─────────────────────────────────────────────────────────


class CriarGrafico(BaseModel):
    dados: list[dict] = Field(description="Dados: [{'label': 'A', 'valor': 10}, ...]")
    tipo: str = Field(default="barras", description="barras, pizza, linha, dispersao")
    titulo: str = Field(default="Gráfico", description="Título do gráfico")
    caminho: str = Field(default="grafico.png", description="Caminho de saída (PNG)")
    largura: int = Field(default=800, description="Largura em pixels")
    altura: int = Field(default=500, description="Altura em pixels")


@registrar_tool(
    nome="criar_grafico",
    descricao="Gera gráfico PNG (barras, pizza, linha, dispersão) a partir de dados.",
    esquema=CriarGrafico,
    categoria="nativo",
)
@com_caminhos("caminho")
def criar_grafico(
    dados: list[dict],
    tipo: str = "barras",
    titulo: str = "Gráfico",
    caminho: str = "grafico.png",
    largura: int = 800,
    altura: int = 500,
    ctx: dict | None = None,
) -> dict:
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return {"erro": "matplotlib não instalado"}

    try:
        labels = [d.get("label", d.get("nome", "")) for d in dados]
        valores = [d.get("valor", d.get("value", 0)) for d in dados]

        fig, ax = plt.subplots(figsize=(largura / 100, altura / 100))

        if tipo == "barras":
            ax.bar(labels, valores)
        elif tipo == "pizza":
            ax.pie(valores, labels=labels, autopct="%1.1f%%")
        elif tipo == "linha":
            ax.plot(labels, valores, marker="o")
        elif tipo == "dispersao":
            x = [d.get("x", i) for i, d in enumerate(dados)]
            ax.scatter(x, valores)
        else:
            ax.bar(labels, valores)

        ax.set_title(titulo)
        plt.tight_layout()
        fig.savefig(caminho, dpi=100)
        plt.close(fig)
        return {"arquivo": caminho, "tipo": tipo, "pontos": len(dados)}
    except Exception as e:
        return {"erro": f"Erro ao criar gráfico: {e}"}


# ── calcular_dias_uteis ───────────────────────────────────────────────────


class CalcularDiasUteis(BaseModel):
    data_inicio: str = Field(description="Data inicial (DD/MM/AAAA ou AAAA-MM-DD)")
    data_fim: str = Field(description="Data final (DD/MM/AAAA ou AAAA-MM-DD)")


_FERIADOS_BR = {
    # Feriados fixos (mês-dia)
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


# ── ler_xml_nf-e ──────────────────────────────────────────────────────────


class LerXMLNFe(BaseModel):
    caminho: str = Field(description="Caminho do XML de NF-e")


@registrar_tool(
    nome="ler_xml_nf_e",
    descricao="Extrai campos principais de XML de NF-e/NFC-e.",
    esquema=LerXMLNFe,
    categoria="nativo",
)
@com_caminhos("caminho")
def ler_xml_nf_e(caminho: str, ctx: dict | None = None) -> dict:
    try:
        import xml.etree.ElementTree as ET
    except ImportError:
        return {"erro": "xml.etree não disponível"}

    try:
        tree = ET.parse(caminho)
        root = tree.getroot()
    except Exception as e:
        return {"erro": f"Erro ao parsear XML: {e}"}

    ns = {"nfe": "http://www.portalfiscal.inf.br/nfe"}

    def _text(caminho_xpath: str) -> str:
        el = root.find(caminho_xpath, ns)
        return el.text if el is not None else ""

    resultado = {
        "chave": _text(".//nfe:protNFe/nfe:infProt/nfe:chNFe") or _text(".//nfe:infNFe/@Id"),
        "numero": _text(".//nfe:ide/nfe:nNF"),
        "serie": _text(".//nfe:ide/nfe:serie"),
        "emissao": _text(".//nfe:ide/nfe:dhEmi"),
        "tipo_emissao": _text(".//nfe:ide/nfe:tpEmis"),
        "emitente_cnpj": _text(".//nfe:emit/nfe:CNPJ"),
        "emitente_nome": _text(".//nfe:emit/nfe:xNome"),
        "destinatario_cpf": _text(".//nfe:dest/nfe:CPF"),
        "destinatario_cnpj": _text(".//nfe:dest/nfe:CNPJ"),
        "destinatario_nome": _text(".//nfe:dest/nfe:xNome"),
        "valor_total": _text(".//nfe:ICMSTot/nfe:vNF"),
        "valor_icms": _text(".//nfe:ICMSTot/nfe:vICMS"),
        "valor_ipi": _text(".//nfe:ICMSTot/nfe:vIPI"),
        "valor_pis": _text(".//nfe:ICMSTot/nfe:vPIS"),
        "valor_cofins": _text(".//nfe:ICMSTot/nfe:vCOFINS"),
    }

    itens = []
    for item in root.findall(".//nfe:det", ns):
        prod = item.find("nfe:prod", ns)
        if prod is not None:
            itens.append(
                {
                    "numero": item.get("nItem"),
                    "codigo": _text_from(prod, "nfe:cProd"),
                    "descricao": _text_from(prod, "nfe:xProd"),
                    "ncm": _text_from(prod, "nfe:NCM"),
                    "quantidade": _text_from(prod, "nfe:qCom"),
                    "valor_unitario": _text_from(prod, "nfe:vUnCom"),
                    "valor_total": _text_from(prod, "nfe:vProd"),
                }
            )

    resultado["itens"] = itens
    resultado["total_itens"] = len(itens)
    return resultado


def _text_from(parent, tag: str) -> str:
    el = parent.find(tag)
    return el.text if el is not None else ""


# ── hash_texto ────────────────────────────────────────────────────────────


class HashTexto(BaseModel):
    texto: str = Field(description="Texto para gerar hash")
    algoritmo: str = Field(default="sha256", description="md5, sha1, sha256")


@registrar_tool(
    nome="hash_texto",
    descricao="Gera hash MD5, SHA1 ou SHA256 de um texto.",
    esquema=HashTexto,
    categoria="nativo",
)
def hash_texto(texto: str, algoritmo: str = "sha256", ctx: dict | None = None) -> dict:
    algoritmos = {"md5": hashlib.md5, "sha1": hashlib.sha1, "sha256": hashlib.sha256}
    func = algoritmos.get(algoritmo)
    if not func:
        return {"erro": f"Algoritmo '{algoritmo}' não suportado. Use: md5, sha1, sha256"}
    h = func(texto.encode("utf-8")).hexdigest()
    return {"texto": texto[:100], "algoritmo": algoritmo, "hash": h}


# ── contar_tokens ─────────────────────────────────────────────────────────


class ContarTokens(BaseModel):
    texto: str = Field(description="Texto para contar tokens")


@registrar_tool(
    nome="contar_tokens",
    descricao="Estima contagem de tokens para gerenciamento de contexto LLM.",
    esquema=ContarTokens,
    categoria="nativo",
)
def contar_tokens(texto: str, ctx: dict | None = None) -> dict:
    try:
        import tiktoken

        enc = tiktoken.get_encoding("cl100k_base")
        tokens = len(enc.encode(texto))
    except ImportError:
        # Estimativa: ~4 chars por token
        tokens = len(texto) // 4
    return {"chars": len(texto), "tokens_estimados": tokens}


# ══════════════════════════════════════════════════════════════════════════════
# TIER 3 — Valor médio, complexidade variada
# ══════════════════════════════════════════════════════════════════════════════


# ── ler_docx ──────────────────────────────────────────────────────────────


class LerDocx(BaseModel):
    caminho: str = Field(description="Caminho do arquivo Word (.docx)")


@registrar_tool(
    nome="ler_docx",
    descricao="Extrai texto de documentos Word (.docx).",
    esquema=LerDocx,
    categoria="nativo",
)
@com_caminhos("caminho")
def ler_docx(caminho: str, ctx: dict | None = None) -> dict:
    try:
        from docx import Document
    except ImportError:
        return {"erro": "python-docx não instalado"}
    try:
        doc = Document(caminho)
        texto = "\n".join(p.text for p in doc.paragraphs)
        return {"arquivo": caminho, "paragrafos": len(doc.paragraphs), "texto": texto}
    except Exception as e:
        return {"erro": f"Erro ao ler DOCX: {e}"}


# ── gerar_docx ────────────────────────────────────────────────────────────


class GerarDocx(BaseModel):
    caminho: str = Field(description="Caminho de saída (.docx)")
    titulo: str = Field(default="", description="Título do documento")
    conteudo: str = Field(description="Conteúdo texto")


@registrar_tool(
    nome="gerar_docx",
    descricao="Gera documento Word (.docx) a partir de texto.",
    esquema=GerarDocx,
    categoria="nativo",
)
@com_caminhos("caminho")
def gerar_docx(caminho: str, titulo: str = "", conteudo: str = "", ctx: dict | None = None) -> dict:
    try:
        from docx import Document
        from docx.shared import Pt
    except ImportError:
        return {"erro": "python-docx não instalado"}
    try:
        doc = Document()
        if titulo:
            doc.add_heading(titulo, level=1)
        for paragrafo in conteudo.split("\n"):
            if paragrafo.strip():
                doc.add_paragraph(paragrafo)
        doc.save(caminho)
        return {"arquivo": caminho, "titulo": titulo}
    except Exception as e:
        return {"erro": f"Erro ao gerar DOCX: {e}"}


# ── criar_pptx ────────────────────────────────────────────────────────────


class CriarPPTX(BaseModel):
    caminho: str = Field(description="Caminho de saída (.pptx)")
    titulo: str = Field(description="Título da apresentação")
    slides: list[dict] = Field(description="[{'titulo': '...', 'conteudo': '...'}]")


@registrar_tool(
    nome="criar_pptx",
    descricao="Gera apresentação PowerPoint (.pptx).",
    esquema=CriarPPTX,
    categoria="nativo",
)
@com_caminhos("caminho")
def criar_pptx(caminho: str, titulo: str, slides: list[dict], ctx: dict | None = None) -> dict:
    try:
        from pptx import Presentation
    except ImportError:
        return {"erro": "python-pptx não instalado"}
    try:
        prs = Presentation()
        # Slide de título
        slide_layout = prs.slide_layouts[0]
        slide = prs.slides.add_slide(slide_layout)
        slide.shapes.title.text = titulo
        # Slides de conteúdo
        for s in slides:
            slide_layout = prs.slide_layouts[1]
            slide = prs.slides.add_slide(slide_layout)
            slide.shapes.title.text = s.get("titulo", "")
            slide.placeholders[1].text = s.get("conteudo", "")
        prs.save(caminho)
        return {"arquivo": caminho, "slides": len(slides) + 1}
    except Exception as e:
        return {"erro": f"Erro ao gerar PPTX: {e}"}


# ── comprimir_pdf ─────────────────────────────────────────────────────────


class ComprimirPDF(BaseModel):
    entrada: str = Field(description="PDF de entrada")
    saida: str = Field(description="PDF de saída")


@registrar_tool(
    nome="comprimir_pdf",
    descricao="Remove imagens embutidas para reduzir tamanho do PDF.",
    esquema=ComprimirPDF,
    categoria="nativo",
)
@com_caminhos("entrada", "saida")
def comprimir_pdf(entrada: str, saida: str, ctx: dict | None = None) -> dict:
    try:
        import pymupdf
    except ImportError:
        return {"erro": "pymupdf não instalado"}
    try:
        doc = pymupdf.open(entrada)
        doc.save(saida, garbage=4, deflate=True)
        doc.close()
        return {"entrada": entrada, "saida": saida}
    except Exception as e:
        return {"erro": f"Erro ao comprimir: {e}"}


# ── juntar_pdfs ───────────────────────────────────────────────────────────


class JuntarPDFs(BaseModel):
    arquivos: list[str] = Field(description="Lista de caminhos de PDFs")
    saida: str = Field(description="Caminho de saída")


@registrar_tool(
    nome="juntar_pdfs",
    descricao="Junta múltiplos PDFs em um único arquivo.",
    esquema=JuntarPDFs,
    categoria="nativo",
)
@com_caminhos("arquivos", "saida")
def juntar_pdfs(arquivos: list[str], saida: str, ctx: dict | None = None) -> dict:
    try:
        import pymupdf
    except ImportError:
        return {"erro": "pymupdf não instalado"}
    try:
        saida_doc = pymupdf.open()
        for arq in arquivos:
            doc = pymupdf.open(arq)
            saida_doc.insert_pdf(doc)
            doc.close()
        saida_doc.save(saida)
        saida_doc.close()
        return {"arquivos": len(arquivos), "saida": saida}
    except Exception as e:
        return {"erro": f"Erro ao juntar PDFs: {e}"}


# ── dividir_pdf ───────────────────────────────────────────────────────────


class DividirPDF(BaseModel):
    caminho: str = Field(description="PDF de entrada")
    paginas: str = Field(description="Páginas para extrair (ex: 1-3, 5, 7-9)")


@registrar_tool(
    nome="dividir_pdf",
    descricao="Extrai páginas específicas de um PDF para um novo arquivo.",
    esquema=DividirPDF,
    categoria="nativo",
)
@com_caminhos("caminho")
def dividir_pdf(caminho: str, paginas: str, ctx: dict | None = None) -> dict:
    try:
        import pymupdf
    except ImportError:
        return {"erro": "pymupdf não instalado"}
    try:
        doc = pymupdf.open(caminho)
        saida = caminho.replace(".pdf", "_extraido.pdf")
        saida_doc = pymupdf.open()
        indices = _parsear_paginas(paginas, len(doc))
        for idx in indices:
            saida_doc.insert_pdf(doc, from_page=idx, to_page=idx)
        saida_doc.save(saida)
        saida_doc.close()
        doc.close()
        return {"arquivo": saida, "paginas_extraidas": len(indices)}
    except Exception as e:
        return {"erro": f"Erro ao dividir PDF: {e}"}


# ── resumo_texto ──────────────────────────────────────────────────────────


class ResumoTexto(BaseModel):
    texto: str = Field(description="Texto para resumir")
    max_frases: int = Field(default=5, description="Número máximo de frases no resumo")


@registrar_tool(
    nome="resumo_texto",
    descricao="Gera resumo extrativo de texto (frases mais relevantes).",
    esquema=ResumoTexto,
    categoria="nativo",
)
def resumo_texto(texto: str, max_frases: int = 5, ctx: dict | None = None) -> dict:
    # Resumo baseado em frequência de palavras (extrativo simples)
    import re
    from collections import Counter

    # Tokeniza em frases
    frases = re.split(r"[.!?]+", texto)
    frases = [f.strip() for f in frases if len(f.strip()) > 20]

    if not frases:
        return {"texto": texto[:200], "resumo": texto[:200], "frases": 1}

    # Conta frequência de palavras significativas
    stopwords = {
        "o",
        "a",
        "os",
        "as",
        "um",
        "uma",
        "uns",
        "umas",
        "de",
        "do",
        "da",
        "dos",
        "das",
        "em",
        "no",
        "na",
        "nos",
        "nas",
        "por",
        "para",
        "com",
        "sem",
        "sob",
        "entre",
        "que",
        "se",
        "não",
        "mais",
        "ou",
        "e",
        "é",
        "foi",
        "ser",
        "está",
        "tem",
        "sua",
        "seu",
        "ao",
        "aos",
        "à",
        "às",
    }
    palavras = re.findall(r"\w+", texto.lower())
    palavras = [p for p in palavras if p not in stopwords and len(p) > 3]
    freq = Counter(palavras)

    # Pontua cada frase
    pontuacao = []
    for frase in frases:
        tokens = re.findall(r"\w+", frase.lower())
        score = sum(freq.get(t, 0) for t in tokens) / max(len(tokens), 1)
        pontuacao.append((score, frase))

    # Seleciona as top frases (mantém ordem original)
    pontuacao.sort(key=lambda x: x[0], reverse=True)
    selecionadas = [f for _, f in pontuacao[:max_frases]]

    # Reordena pela posição original
    ordem = {f: i for i, f in enumerate(frases)}
    selecionadas.sort(key=lambda f: ordem.get(f, 0))

    return {
        "resumo": ". ".join(selecionadas) + ".",
        "frases_selecionadas": len(selecionadas),
        "total_frases": len(frases),
    }


# ── validar_email ─────────────────────────────────────────────────────────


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
        mx_existe = None  # Não foi possível verificar

    return {"email": email, "formato_valido": True, "mx_existe": mx_existe}


# ══════════════════════════════════════════════════════════════════════════════
# AUTO-REGISTRO
# ══════════════════════════════════════════════════════════════════════════════

# Todas as ferramentas são registradas via @registrar_tool ao importar este módulo.
# O ToolBus já importa este módulo automaticamente via _registrar_builtins().
