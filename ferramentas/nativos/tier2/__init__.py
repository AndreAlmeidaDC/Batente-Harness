# TRACE: 008-alta-coesao-baixo-acoplamento | Tools nativas Tier 2: alto valor, média complexidade (8 tools) | sha256:9adc7db9
"""Tier 2: Tools nativas de alto valor e média complexidade.

Inclui: PDF tabelas, geração PDF/gráficos, dias úteis, XML NF-e, hash, tokens.
"""

from . import (
    calcular_dias_uteis,
    contar_tokens,
    criar_grafico,
    gerar_pdf,
    hash_texto,
    ler_pdf_tabelas,
    ler_xml_nf_e,
)
