# TRACE: 008-alta-coesao-baixo-acoplamento | Fronteira do Harness para uma instância EpochDB de tenant e namespace. | sha256:b7250419
"""Fronteira do Harness para uma instância EpochDB de tenant e namespace.

Duas implementações do contrato ``BackendRAG`` vivem neste domínio:

- ``RepositorioRagEpochDB`` — modo embarcado (SDK na mesma máquina);
- ``RemoteEpochDB`` — modo remoto (``rag/services/cliente_epochdb.py``).

O seletor ``criar_backend_epochdb`` escolhe uma delas pela flag
``EPOCHDB_URL`` e bloqueia o modo embarcado em processo que não pode
compartilhar arquivo (M08: gunicorn multiprocesso e Celery worker).
"""

from __future__ import annotations

import logging
import os
import sys
import time
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

import httpx
from django.conf import settings
from epochdb import EpochDB

from rag.contracts import BackendRAG
from rag.services.cliente_epochdb import RemoteEpochDB
from rag.services.embedder_proxy import EmbedderRemoto, usar_modo_embedding
from rag.services.escopo_epochdb import filtros_escopo, metadados_escopo

logger = logging.getLogger(__name__)


class RepositorioRagEpochDB:
    """Adapta a API EpochDB ao contrato de persistência do domínio RAG.

    A instância física fica isolada por tenant e namespace. Toda operação de
    busca também aplica esses identificadores como filtros lógicos.
    """

    def __init__(
        self,
        *,
        diretorio: str | Path,
        tenant_id: str,
        namespace: str,
        modelo_embedding: str,
        dimensao: int,
        fingerprint: str,
        url_embedder: str,
        token_embedder: str = "",
        cliente_http: httpx.Client | None = None,
        fabrica_epochdb: Callable[..., EpochDB] = EpochDB,
    ) -> None:
        if not tenant_id.strip():
            raise ValueError("O identificador do tenant é obrigatório")
        if not namespace.strip():
            raise ValueError("O namespace do RAG é obrigatório")
        if not modelo_embedding.strip():
            raise ValueError("O modelo de embedding é obrigatório")

        self._tenant_id = tenant_id
        self._namespace = namespace
        self._embedder = EmbedderRemoto(
            url=url_embedder,
            tenant_id=tenant_id,
            dimensao=dimensao,
            fingerprint=fingerprint,
            token=token_embedder,
            cliente=cliente_http,
        )
        self._banco = fabrica_epochdb(
            storage_dir=str(diretorio),
            tenant=tenant_id,
            namespace=namespace,
            embedding_model=modelo_embedding,
            dim=dimensao,
            auto_extract=False,
            wal_use_uring=False,
        )

        # O SDK não expõe setter público para injetar o embedder. Esse acesso
        # privado fica encapsulado aqui e é protegido pelo teste de contrato.
        self._banco._embedder = self._embedder

    def guardar(
        self,
        texto: str,
        *,
        metadados: dict[str, Any] | None = None,
        triplas: Iterable[tuple[str, str, str]] | None = None,
    ) -> str:
        """Armazena uma memória com proveniência de tenant e namespace."""
        metadados_seguros = self._metadados_seguros(metadados)
        with usar_modo_embedding("documento"):
            return self._banco.remember(
                text=texto,
                triples=list(triplas) if triplas is not None else None,
                metadata=metadados_seguros,
            )

    def guardar_lote(self, itens: Iterable[dict[str, Any]]) -> list[str]:
        """Armazena vários chunks em uma chamada ao batch do EpochDB.

        Cada item pode conter opcionalmente ``atom_id`` (preservação de ID
        do chamador, suportada pelo `remember_batch` da 1.14.x) e ``triplas``.
        """
        lote = []
        for item in itens:
            texto = item.get("texto")
            if not isinstance(texto, str):
                raise ValueError("Cada item do lote precisa conter texto")

            metadados = self._metadados_seguros(item.get("metadados"))
            triplas = item.get("triplas")
            if triplas is not None:
                metadados["triples"] = list(triplas)

            entrada: dict[str, Any] = {"text": texto, "metadata": metadados}
            atom_id = item.get("atom_id")
            if atom_id:
                entrada["atom_id"] = atom_id
            lote.append(entrada)

        with usar_modo_embedding("documento"):
            return self._banco.remember_batch(lote)

    def buscar(
        self,
        consulta: str,
        *,
        limite: int = 5,
        filtros: dict[str, Any] | None = None,
        min_score: float = 0.0,
        expand_hops: int = 0,
        cold_search_mode: str | None = None,
        context_window: int = 0,
    ) -> list[Any]:
        """Recupera memórias vetoriais sem permitir troca de escopo.

        ``min_score`` existe para a listagem sem ranking (a fachada usa
        ``-1.0``): o SDK corta resultados com score menor que o mínimo e a
        busca normal mantém o corte padrão do provedor (0.0).

        ``expand_hops`` ativa busca multi-salto no grafo; ``cold_search_mode``
        escolhe a estratégia de busca no cold tier; ``context_window`` propaga
        parâmetros de contexto para o armazenamento.
        """
        filtros_seguros = self._filtros_seguros(filtros)
        with usar_modo_embedding("consulta"):
            return self._banco.query(
                consulta,
                k=limite,
                filters=filtros_seguros,
                min_score=min_score,
                expand_hops=expand_hops,
                cold_search_mode=cold_search_mode,
                context_window=context_window,
            )

    def buscar_grafo(
        self,
        consulta: str,
        *,
        saltos: int = 2,
        limite: int = 5,
        filtros: dict[str, Any] | None = None,
    ) -> list[Any]:
        """Recupera relações do grafo dentro do tenant e namespace atuais."""
        filtros_seguros = self._filtros_seguros(filtros)
        with usar_modo_embedding("consulta"):
            return self._banco.multi_hop(
                consulta,
                hops=saltos,
                k=limite,
                filters=filtros_seguros,
            )

    def apagar(self, memory_id: str, *, permanente: bool = True) -> None:
        """Remove uma memória do índice EpochDB."""
        self._banco.delete(memory_id, hard=permanente)

    def fechar(self) -> None:
        """Fecha a instância EpochDB e o cliente HTTP de propriedade local."""
        try:
            self._banco.close()
        finally:
            self._embedder.close()

    def _metadados_seguros(self, metadados: dict[str, Any] | None) -> dict[str, Any]:
        return metadados_escopo(metadados, tenant_id=self._tenant_id, namespace=self._namespace)

    def _filtros_seguros(self, filtros: dict[str, Any] | None) -> dict[str, Any]:
        return filtros_escopo(filtros, tenant_id=self._tenant_id, namespace=self._namespace)


# ── Seletor de modo (T003) ──────────────────────────────────────────────

#: Título da recusa quando o processo não pode compartilhar um índice local.
MODO_EMBARCADO_BLOQUEADO = "Modo embarcado do EpochDB bloqueado"


def motivo_bloqueio_modo_embarcado(
    argv: list[str] | None = None,
    env: dict[str, str] | None = None,
) -> str | None:
    """Motivo pelo qual o processo atual não pode usar o modo embarcado.

    Um índice HNSW em memória é de um processo só: gunicorn multiprocesso e
    Celery worker rodariam escritores concorrentes sobre o mesmo arquivo
    (M08). Nesses casos exige-se ``EPOCHDB_URL`` apontando para o serviço.

    Args:
        argv: argumentos do processo (default: ``sys.argv``).
        env: variáveis do processo (default: ``os.environ``).

    Returns:
        Descrição do bloqueio ou ``None`` quando o modo embarcado é seguro.
    """
    argumentos = list(sys.argv if argv is None else argv)
    variaveis = os.environ if env is None else env

    workers = _workers_do_gunicorn(argumentos, variaveis)
    if workers > 1:
        return f"gunicorn com {workers} workers"
    if _e_celery_worker(argumentos):
        return "processo de celery worker"
    return None


def criar_backend_epochdb(
    *,
    tenant_id: str,
    namespace: str,
    modelo_embedding: str = "",
    dimensao: int = 0,
    fingerprint: str = "",
    url_embedder: str = "",
    token_embedder: str = "",
    diretorio: str | Path | None = None,
    cliente_http: httpx.Client | None = None,
    tentativas: int = 3,
    espera: Callable[[float], None] = time.sleep,
) -> BackendRAG:
    """Escolhe a implementação do ``BackendRAG`` conforme a flag (D-09).

    ``EPOCHDB_URL`` setada → cliente remoto; vazia → repositório embarcado,
    desde que o processo possa ser o único escritor (``motivo_bloqueio``).

    Raises:
        ValueError: URL ausente no modo embarcado bloqueado, ou processo
            com múltiplos workers / Celery worker.
    """
    url = str(getattr(settings, "EPOCHDB_URL", "") or "").strip()
    if url:
        return RemoteEpochDB(
            url=url,
            tenant_id=tenant_id,
            namespace=namespace,
            timeout=float(getattr(settings, "EPOCHDB_TIMEOUT", 10) or 10),
            token=str(getattr(settings, "EPOCHDB_TOKEN", "") or ""),
            cliente=cliente_http,
            tentativas=tentativas,
            espera=espera,
        )

    motivo = motivo_bloqueio_modo_embarcado()
    if motivo:
        raise ValueError(
            f"{MODO_EMBARCADO_BLOQUEADO}: {motivo}. "
            "Defina EPOCHDB_URL apontando para o serviço epochdb."
        )

    return RepositorioRagEpochDB(
        diretorio=str(diretorio or getattr(settings, "EPOCHDB_STORAGE_DIR", "")),
        tenant_id=tenant_id,
        namespace=namespace,
        modelo_embedding=modelo_embedding,
        dimensao=dimensao,
        fingerprint=fingerprint,
        url_embedder=url_embedder,
        token_embedder=token_embedder,
        cliente_http=cliente_http,
    )


def _workers_do_gunicorn(argumentos: list[str], variaveis: Any) -> int:
    """Lê ``--workers`` (ou ``WEB_CONCURRENCY``) dos argumentos/env."""
    for indice, argumento in enumerate(argumentos):
        if argumento == "--workers" and indice + 1 < len(argumentos):
            return _inteiro_positivo(argumentos[indice + 1])
        if argumento.startswith("--workers="):
            return _inteiro_positivo(argumento.partition("=")[2])
    return _inteiro_positivo(str(variaveis.get("WEB_CONCURRENCY", "1")))


def _e_celery_worker(argumentos: list[str]) -> bool:
    """Detecta um processo real de Celery worker (``celery ... worker``)."""
    if not argumentos:
        return False
    primeiro = Path(str(argumentos[0])).name.lower()
    if "celery" not in primeiro:
        return False
    return any(str(argumento).lower() == "worker" for argumento in argumentos[1:])


def _inteiro_positivo(valor: Any) -> int:
    try:
        return max(1, int(valor))
    except (TypeError, ValueError):
        return 1
