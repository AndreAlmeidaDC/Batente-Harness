# TRACE: 008-alta-coesao-baixo-acoplamento | Versão do release em fonte única (T195). | sha256:490a97d0
"""Versão do release em fonte única (T195).

O projeto é uma **aplicação** (`[tool.uv] package = false`): não há wheel
para instalar, então a versão vive no `pyproject.toml` e é lida em runtime
pelo `tomllib` da stdlib. O healthcheck e os logs de release reportam esse
valor, e a tag da imagem no Compose é a mesma (`HARNESS_VERSION`).
"""

from __future__ import annotations

import tomllib
from functools import lru_cache
from pathlib import Path

DESCONHECIDA = "desconhecida"
NOME_PROJETO = "harness-base-pme"


@lru_cache(maxsize=1)
def versao_atual() -> str:
    """Versão declarada em ``pyproject.toml`` (`DESCONHECIDA` se ausente).

    Returns:
        String de versão (ex.: ``"0.2.0"``).
    """
    raiz = Path(__file__).resolve().parent.parent
    pyproject = raiz / "pyproject.toml"
    if not pyproject.exists():
        return DESCONHECIDA
    try:
        with pyproject.open("rb") as arquivo:
            projeto = tomllib.load(arquivo).get("project", {})
    except (OSError, tomllib.TOMLDecodeError):
        return DESCONHECIDA

    versao = str(projeto.get("version", "")).strip()
    nome = str(projeto.get("name", "")).strip()
    if not versao or nome != NOME_PROJETO:
        return DESCONHECIDA
    return versao
