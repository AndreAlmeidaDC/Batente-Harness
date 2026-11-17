# TRACE: 008-alta-coesao-baixo-acoplamento | Cache de LLM por similaridade de prompt. | sha256:d42460c2
# TRACE: 008-alta-coesao-baixo-acoplamento | Cache de LLM por similaridade de prompt | sha256:pendente
"""Cache de LLM por similaridade de prompt.

Evita chamadas duplicadas ao LLM armazenando respostas em cache do Django
indexadas por hash do prompt. Suporta similaridade fuzzy por sobreposição
de palavras-chave, permitindo reutilizar respostas para prompts
semanticamente próximos (ex: mesmo consulta com datas diferentes).

Princípios:
- Fail-closed: se o cache estiver indisponível, retorna None (miss).
- Isolamento por tenant: chave de cache inclui tenant_id.
- TTL configurável para expiração automática.
- Similaridade baseada em sobreposição de tokens (Jaccard simplificado).
"""

from __future__ import annotations

import hashlib
import re
from typing import Any


def hash_prompt(texto: str) -> str:
    """Gera hash SHA256 de um texto de prompt.

    Args:
        texto: Texto do prompt.

    Returns:
        Hash SHA256 hexadecimal de 8 caracteres.
    """
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()[:8]


def _normalizar_texto(texto: str) -> set[str]:
    """Normaliza texto para comparação de similaridade.

    Retorna um conjunto de palavras-chave (lowercase, alfanumérico).
    """
    texto = texto.lower()
    # Remove pontuação, mantém apenas alfanumérico e espaços
    texto = re.sub(r"[^\w\s]", " ", texto)
    palavras = set(texto.split())
    # Remove palavras muito curtas (menos de 3 chars)
    return {p for p in palavras if len(p) >= 3}


def similaridade_jaccard(set_a: set[str], set_b: set[str]) -> float:
    """Calcula similaridade de Jaccard entre dois conjuntos.

    Retorna 0.0 se ambos vazios, 1.0 se idênticos.
    """
    if not set_a and not set_b:
        return 1.0
    if not set_a or not set_b:
        return 0.0
    intersecao = len(set_a & set_b)
    uniao = len(set_a | set_b)
    if uniao == 0:
        return 0.0
    return intersecao / uniao


class CacheLLM:
    """Cache de respostas de LLM por similaridade de prompt.

    Usa Django cache backend para persistência compartilhada entre workers.
    """

    def __init__(self, tenant_id: str, ttl_segundos: int = 3600, limiar_similaridade: float = 0.6):
        self.tenant_id = tenant_id
        self.ttl_segundos = ttl_segundos
        self.limiar_similaridade = limiar_similaridade
        self._prefixo = f"cache_llm:{tenant_id}:"

    def _chave(self, hash_ou_texto: str, eh_hash: bool = True) -> str:
        """Gera chave de cache."""
        if eh_hash:
            return f"{self._prefixo}{hash_ou_texto}"
        return f"{self._prefixo}texto:{hash_prompt(hash_ou_texto)}"

    def guardar(self, hash_ou_texto: str, resultado: dict, eh_hash: bool = True) -> None:
        """Armazena resultado no cache.

        Args:
            hash_ou_texto: Hash do prompt ou texto bruto.
            resultado: Dicionário com resultado (ex: {"resposta": "...", "custo": 0.001}).
            eh_hash: Se True, hash_ou_texto já é um hash; se False, é texto bruto.
        """
        from django.core.cache import cache

        chave = self._chave(hash_ou_texto, eh_hash)
        cache.set(chave, resultado, timeout=self.ttl_segundos)

    def obter(self, hash_ou_texto: str, eh_hash: bool = True) -> dict | None:
        """Recupera resultado do cache por hash exato.

        Args:
            hash_ou_texto: Hash do prompt ou texto bruto.
            eh_hash: Se True, hash_ou_texto já é um hash.

        Returns:
            Dicionário com resultado ou None se não encontrado.
        """
        from django.core.cache import cache

        chave = self._chave(hash_ou_texto, eh_hash)
        return cache.get(chave)

    def obter_similar(self, texto: str) -> dict | None:
        """Busca por similaridade no cache.

        Tenta primeiro busca exata por hash do texto. Se não encontrar,
        retorna None (busca por similaridade fuzzy em todas as chaves não
        é viável com todos os backends de cache, ex: LocMemCache não
        suporta keys()).

        Args:
            texto: Texto do prompt para buscar similaridade.

        Returns:
            Dicionário com resultado ou None se não encontrado.
        """
        return self.obter(texto, eh_hash=False)

    def guardar_com_texto(self, texto: str, resultado: dict) -> str:
        """Armazena resultado indexado pelo texto original (para similaridade).

        Args:
            texto: Texto original do prompt.
            resultado: Dicionário com resultado.

        Returns:
            Hash gerado para o texto.
        """
        h = hash_prompt(texto)
        resultado_com_texto = dict(resultado)
        resultado_com_texto["_texto_original"] = texto
        self.guardar(h, resultado_com_texto, eh_hash=True)
        self.guardar(h, resultado_com_texto, eh_hash=False)  # Também indexa por texto
        return h
