# TRACE: 008-alta-coesao-baixo-acoplamento | Agregação map-reduce sem LLM do snapshot de entidades e relações. | sha256:6c009013
"""Agregação map-reduce sem LLM do snapshot de entidades e relações.

Consolida os resultados de extração por chunk em um snapshot único:
dedup de entidades pelo nome normalizado (minúsculo + unidecode) e
acúmulo de frequência das relações.
"""

import logging
from collections import defaultdict

from unidecode import unidecode

logger = logging.getLogger(__name__)


def normalizar_nome(nome: str) -> str:
    """Normaliza um nome para dedup determinístico (chave de triplas)."""
    return unidecode(nome.strip().lower())


def agregar_snapshot(extracoes: list[dict]) -> dict:
    """Agrega as extrações de vários chunks em um snapshot.

    Args:
        extracoes: lista de dicts com ``entidades`` e ``relacoes``.

    Returns:
        Dict com ``entidades`` (lista) e ``relacoes`` (lista com
        ``strength`` e ``count``).
    """
    entidades: dict[str, dict] = {}
    relacoes: dict[tuple[str, str, str], dict] = {}

    for extracao in extracoes:
        for ent in extracao.get("entidades", []):
            nome = str(ent.get("nome", "")).strip()
            if not nome:
                continue
            chave = normalizar_nome(nome)
            if chave not in entidades:
                entidades[chave] = {
                    "nome": nome,
                    "tipo": str(ent.get("tipo", "DESCONHECIDO")).upper(),
                    "descricao": ent.get("descricao", ""),
                    "freq": 1,
                }
            else:
                entidades[chave]["freq"] += 1

        for rel in extracao.get("relacoes", []):
            origem = str(rel.get("origem", "")).strip()
            destino = str(rel.get("destino", "")).strip()
            tipo = str(rel.get("tipo", "RELACIONADO_A")).upper()
            if not origem or not destino:
                continue
            chave = (normalizar_nome(origem), normalizar_nome(destino), tipo)
            if chave not in relacoes:
                relacoes[chave] = {
                    "origem": origem,
                    "destino": destino,
                    "tipo": tipo,
                    "descricao": rel.get("descricao", ""),
                    "count": 1,
                    "strength": 1,
                }
            else:
                relacoes[chave]["count"] += 1
                relacoes[chave]["strength"] += 1

    return {
        "entidades": list(entidades.values()),
        "relacoes": list(relacoes.values()),
    }
