# TRACE: 008-alta-coesao-baixo-acoplamento | Embedder HTTP do EpochDB, mediado pelo aplicativo e com contexto por tarefa. | sha256:ad26a0d1
"""Embedder HTTP do EpochDB, mediado pelo aplicativo e com contexto por tarefa."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Literal

import httpx
import numpy as np
from django.urls import reverse

ModoEmbedding = Literal["consulta", "documento"]


def url_embed_interno(base: str) -> str:
    """Resolve a URL da view interna de embeddings a partir da base (B2).

    ``RAG_EMBED_URL`` é a base do app (``http://app:8000``) — como a
    ``epochdb_server``/``servidor_multitenant`` já tratam — e esta função
    monta o endpoint completo; aceita também a URL já montada.

    Args:
        base: base do app ou endpoint ``.../internal/embed``.

    Returns:
        Endpoint completo (``.../internal/embed/``) ou ``""`` se a base
        estiver vazia.
    """
    normalizada = str(base or "").strip().rstrip("/")
    if not normalizada:
        return ""
    caminho = reverse("rag:embed_interno")
    sufixo = caminho.rstrip("/")
    if normalizada.endswith(sufixo):
        normalizada = normalizada[: -len(sufixo)]
    return f"{normalizada}{caminho}"


_MODO_EMBEDDING: ContextVar[ModoEmbedding] = ContextVar(
    "rag_modo_embedding",
    default="documento",
)


@contextmanager
def usar_modo_embedding(modo: ModoEmbedding) -> Iterator[None]:
    """Define o tipo de texto do embedding apenas no contexto atual.

    Args:
        modo: ``consulta`` para texto de busca ou ``documento`` para indexação.

    Raises:
        ValueError: se o modo não for suportado.
    """
    if modo not in ("consulta", "documento"):
        raise ValueError(f"Modo de embedding inválido: {modo!r}")

    token = _MODO_EMBEDDING.set(modo)
    try:
        yield
    finally:
        _MODO_EMBEDDING.reset(token)


class EmbedderRemoto:
    """Solicita embeddings ao app sem expor credenciais ao EpochDB.

    O método ``encode`` mantém o protocolo esperado pelo EpochDB; o endpoint
    HTTP e os parâmetros de negócio permanecem no idioma do Harness.
    """

    def __init__(
        self,
        *,
        url: str,
        tenant_id: str,
        dimensao: int,
        fingerprint: str,
        token: str = "",
        cliente: httpx.Client | None = None,
        timeout: float = 30.0,
    ) -> None:
        if dimensao <= 0:
            raise ValueError("A dimensão do embedding deve ser positiva")
        if not tenant_id.strip():
            raise ValueError("O identificador do tenant é obrigatório")
        if not fingerprint.strip():
            raise ValueError("O fingerprint do índice é obrigatório")

        self._url = url
        self._tenant_id = tenant_id
        self._dimensao = dimensao
        self._fingerprint = fingerprint
        self._token = token
        self._cliente = cliente or httpx.Client(timeout=timeout)
        self._cliente_proprio = cliente is None

    def encode(
        self,
        texto: str | list[str],
        is_query: bool | None = None,
        normalize_embeddings: bool = True,
    ) -> np.ndarray:
        """Gera um vetor ou um lote pela API interna de embeddings.

        ``is_query`` e ``normalize_embeddings`` fazem parte do contrato
        esperado pelo EpochDB (1.14.x): o SDK chama
        ``encode(text, is_query=..., normalize_embeddings=...)`` tanto na
        indexação quanto na busca. Quando ``is_query`` vem explícito, ele
        prevalece sobre o contexto de ``usar_modo_embedding``; sem ele,
        vale o contexto (compatível com chamadas antigas).
        """
        textos = [texto] if isinstance(texto, str) else list(texto)
        if not textos:
            return np.empty((0, self._dimensao), dtype=np.float32)
        if any(not isinstance(item, str) for item in textos):
            raise TypeError("Todos os textos do lote devem ser strings")

        cabecalhos = {"X-Embed-Token": self._token} if self._token else None
        consulta = is_query if is_query is not None else _MODO_EMBEDDING.get() == "consulta"
        resposta = self._cliente.post(
            self._url,
            json={
                "tenant": self._tenant_id,
                "textos": textos,
                "consulta": consulta,
                "index_fingerprint": self._fingerprint,
            },
            headers=cabecalhos,
        )
        resposta.raise_for_status()

        dados = resposta.json()
        if dados.get("dim") != self._dimensao:
            raise ValueError(
                f"Dimensão do embedding incompatível: esperado {self._dimensao}, "
                f"recebido {dados.get('dim')!r}"
            )
        if dados.get("fingerprint") != self._fingerprint:
            raise ValueError("Fingerprint do embedding incompatível com o índice")

        vetores = np.asarray(dados.get("vetores"), dtype=np.float32)
        if vetores.shape != (len(textos), self._dimensao):
            raise ValueError("Quantidade ou dimensão dos vetores recebidos não corresponde ao lote")
        if not np.isfinite(vetores).all():
            raise ValueError("A resposta contém valores de embedding não finitos")

        if normalize_embeddings:
            normas = np.linalg.norm(vetores, axis=1, keepdims=True)
            if np.any(normas <= 1e-12):
                raise ValueError("A resposta contém vetor de embedding nulo")
            vetores = vetores / normas

        return vetores[0] if isinstance(texto, str) else vetores

    def encode_batch(self, textos: list[str], is_query: bool | None = None) -> np.ndarray:
        """Gera embeddings normalizados em uma chamada para o lote."""
        return self.encode(textos, is_query=is_query, normalize_embeddings=True)

    def close(self) -> None:
        """Fecha o cliente HTTP quando ele foi criado por esta instância."""
        if self._cliente_proprio:
            self._cliente.close()
