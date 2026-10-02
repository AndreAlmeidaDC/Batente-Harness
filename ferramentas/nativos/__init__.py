# TRACE: 008-alta-coesao-baixo-acoplamento | Tools nativas: agrega Tier 1, 2 e 3 (30 tools) | sha256:25350b1b
"""Tools nativas do ToolBus — 3 tiers por complexidade.

Tier 1 (10): Alto valor, baixa complexidade — validação BR, formatação, leitura/escrita básicos
Tier 2 (8):  Alto valor, média complexidade — PDF avançado, gráficos, dias úteis, XML, hash, tokens
Tier 3 (12): Valor médio — DOCX/PPTX/PDF ops, resumo, email, utilitários texto
"""

from .tier1 import *
from .tier2 import *
from .tier3 import *
