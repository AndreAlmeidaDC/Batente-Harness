# TRACE: 008-alta-coesao-baixo-acoplamento | Tool nativa: ler_xml_nf_e - Extrai campos principais de XML de NF-e/NFC-e. | sha256:d5f24060
# TRACE: 008-alta-coesao-baixo-acoplamento | Tool: leitura XML NF-e | sha256:corrigido-ler-xml
"""Tool nativa: ler_xml_nf_e - Extrai campos principais de XML de NF-e/NFC-e."""

from __future__ import annotations

from pydantic import BaseModel, Field

from ferramentas.caminhos import com_caminhos
from ferramentas.toolbus import registrar_tool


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

    # A chave da NF-e vem do protocolo (quando assinado) ou do atributo Id do infNFe.
    # ElementTree nao suporta sintaxe de atributo (@) em find(); usa .get("Id") direto.
    inf_nfe = root.find(".//nfe:infNFe", ns)
    chave_do_id = inf_nfe.get("Id", "") if inf_nfe is not None else ""

    resultado = {
        "chave": _text(".//nfe:protNFe/nfe:infProt/nfe:chNFe") or chave_do_id,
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
