# TRACE: 008-alta-coesao-baixo-acoplamento | Tools nativas Tier 3: valor médio, complexidade variada (12 tools) | sha256:976a1f85
"""Tier 3: Tools nativas de valor médio e complexidade variada.

Inclui: DOCX/PPTX/PDF ops, resumo, email, formatação texto, contagem, regex, truncamento.
"""

from . import (
    ler_docx,
    gerar_docx,
    criar_pptx,
    comprimir_pdf,
    juntar_pdfs,
    dividir_pdf,
    ler_xml_nf_e,
    resumo_texto,
    validar_email,
    formatar_texto,
    contar_palavras,
    extrair_regex,
    truncar_texto,
)
