# TRACE: 008-alta-coesao-baixo-acoplamento | Conftest para testes do plugin data-scientist. | sha256:573e9aa7
"""Conftest para testes do plugin data-scientist.

Adiciona o diretório raiz do projeto ao sys.path para imports.
"""

import sys
from pathlib import Path

# Adiciona o diretório raiz do projeto ao path
_PROJECT_ROOT = str(Path(__file__).resolve().parent.parent.parent.parent.parent)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)
