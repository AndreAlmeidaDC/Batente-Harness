# TRACE: 008-alta-coesao-baixo-acoplamento | Cliente HTTP remoto do serviço EpochDB, isolado por ''X-Tenant''. | sha256:c9e51b36
"""Cliente HTTP remoto do serviço EpochDB, isolado por ``X-Tenant``.

Fala o contrato de `interfaces/epochdb-http.md`: rotas ``/remember``,
``/remember_batch``, ``/query``, ``/multi_hop`` e ``/delete``; erros
mapeados para as exceções de `rag.contracts` (retry **só** para 503/timeout).
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from typing import Any

import httpx
from django.conf import settings

from rag.contracts import (
    MemoriaEpochDB,
    ServidorIndisponivel,
    TenantDesconhecido,
    ValidacaoEpochDB,
)
from rag.services.escopo_epochdb import filtros_escopo, metadados_escopo

logger = logging.getLogger(__name__)

#: Backoff do retry: 1s, 2s e 4s (contrato de timeouts da interface).
ATRASOS_TENTATIVA = (1, 2, 4)

#: Timeout padrão do cliente (10s), menor que o ``COORDINATOR_QUERY_TIMEOUT``
#: do servidor EpochDB (12s) para evitar esperar além do limite do coordenador.
TEMPO_LIMITE_PADRAO = 10.0


class RemoteEpochDB:
    """Implementação remota do contrato ``BackendRAG``.

    Toda requisição leva o header ``X-Tenant``; o servidor valida a
    allowlist e recusa com 403 antes de rotear. Nenhuma credencial trafega
    aqui — embeddings e política continuam no app (B2/M04).

    Versão adaptada para a API do EpochDB 1.14.x:
    - Construtor aceita ``url`` completa ou ``host``/``port`` (e um
      ``cliente`` HTTP injetável para teste).
    - Métodos renomeados: ``remember``, ``remember_batch``, ``query``,
      ``multi_hop``, ``delete``.
    - Sem parâmetro ``tenant_id`` no construtor; o isolamento é feito pelo
      header ``X-Tenant`` em cada requisição.
    """

    def __init__(
        self,
        *,
        host: str = "127.0.0.1",
        port: int = 8080,
        url: str | None = None,
        tenant_id: str,
        namespace: str,
        timeout: float | None = None,
        token: str = "",
        tentativas: int = 3,
        espera: Callable[[float], None] = time.sleep,
        cliente: httpx.Client | None = None,
    ) -> None:
        if not tenant_id.strip():
            raise ValueError("O identificador do tenant é obrigatório")
        if not namespace.strip():
            raise ValueError("O namespace do RAG é obrigatório")
        if tentativas < 1:
            raise ValueError("O número de tentativas deve ser positivo")

        base = str(url or "").strip().rstrip("/")
        self._url = base or f"http://{host}:{port}"
        self._tenant_id = tenant_id
        self._namespace = namespace
        self._timeout = (
            timeout
            if timeout is not None
            else float(
                getattr(settings, "EPOCHDB_COORDINATOR_TIMEOUT", TEMPO_LIMITE_PADRAO)
                or TEMPO_LIMITE_PADRAO
            )
        )
        self._token = token
        self._tentativas = tentativas
        self._espera = espera
        self._cliente = cliente or httpx.Client(timeout=self._timeout)
        self._cliente_proprio = cliente is None

    def guardar(
        self,
        texto: str,
        *,
        metadados: dict[str, Any] | None = None,
        triplas: list[tuple[str, str, str]] | None = None,
    ) -> str:
        """Armazena uma memória (triplas em ``metadata.triples``, D-08)."""
        corpo_metadados = metadados_escopo(
            metadados, tenant_id=self._tenant_id, namespace=self._namespace
        )
        if triplas is not None:
            corpo_metadados["triples"] = [list(tripla) for tripla in triplas]

        dados = self._post("/remember", {"text": texto, "metadata": corpo_metadados})
        return str(dados.get("atom_id", ""))

    def guardar_lote(self, itens: list[dict[str, Any]]) -> list[str]:
        """Armazena vários chunks em uma chamada (ingestão multi-chunk, M11)."""
        lote = []
        for item in itens:
            texto = item.get("texto")
            if not isinstance(texto, str):
                raise ValueError("Cada item do lote precisa conter texto")

            corpo_metadados = metadados_escopo(
                item.get("metadados"), tenant_id=self._tenant_id, namespace=self._namespace
            )
            triplas = item.get("triplas")
            if triplas is not None:
                corpo_metadados["triples"] = [list(tripla) for tripla in triplas]
            lote.append({"text": texto, "metadata": corpo_metadados})

        dados = self._post("/remember_batch", {"items": lote})
        return [str(identificador) for identificador in dados.get("atom_ids", [])]

    def buscar(
        self,
        consulta: str,
        *,
        limite: int = 5,
        filtros: dict[str, Any] | None = None,
        min_score: float = 0.0,
        contexto_pleno: bool = False,
    ) -> list[MemoriaEpochDB]:
        """Recupera memórias vetoriais sem permitir troca de escopo.

        ``min_score`` existe para a listagem sem ranking (a fachada usa
        ``-1.0``); a busca normal mantém o corte padrão do provedor (0.0).

        Quando ``contexto_pleno`` é True, envia ``namespace="*"`` nos filtros
        para consulta agregada via wildcard do EpochDB 1.14.x. Requer que o
        agente tenha permissão de contexto pleno no servidor.
        """
        filtros_para_envio = self._filtros(filtros)
        if contexto_pleno:
            filtros_para_envio["namespace"] = "*"
        return self._memorias(
            self._post(
                "/query",
                {
                    "text": consulta,
                    "k": limite,
                    "filters": filtros_para_envio,
                    "min_score": min_score,
                },
            )
        )

    def buscar_grafo(
        self,
        consulta: str,
        *,
        saltos: int = 2,
        limite: int = 5,
        filtros: dict[str, Any] | None = None,
    ) -> list[MemoriaEpochDB]:
        """Recupera relações do grafo dentro do tenant e namespace atuais."""
        return self._memorias(
            self._post(
                "/multi_hop",
                {
                    "text": consulta,
                    "hops": saltos,
                    "k": limite,
                    "filters": self._filtros(filtros),
                },
            )
        )

    def apagar(self, memory_id: str, *, permanente: bool = True) -> None:
        """Remove uma memória do índice (soft/hard, idempotente)."""
        self._post("/delete", {"memory_id": memory_id, "hard": permanente})

    def fechar(self) -> None:
        """Fecha o cliente HTTP quando ele foi criado por esta instância."""
        if self._cliente_proprio:
            self._cliente.close()

    def _filtros(self, filtros: dict[str, Any] | None) -> dict[str, Any]:
        return filtros_escopo(filtros, tenant_id=self._tenant_id, namespace=self._namespace)

    def _post(self, rota: str, corpo: dict[str, Any]) -> dict[str, Any]:
        """Envia ``POST`` com retry só para 503/timeout (contrato §6)."""
        destino = f"{self._url}{rota}"
        cabecalhos = {"X-Tenant": self._tenant_id}
        if self._token:
            cabecalhos["Authorization"] = f"Bearer {self._token}"
        ultimo_erro: Exception | None = None

        for tentativa in range(self._tentativas):
            try:
                resposta = self._cliente.post(
                    destino,
                    json=corpo,
                    headers=cabecalhos,
                    timeout=self._timeout,
                )
            except (httpx.TimeoutException, httpx.ConnectError) as exc:
                ultimo_erro = exc
                if tentativa + 1 >= self._tentativas:
                    break
                logger.warning(
                    "EpochDB inacessível (%s), tentativa %s/%s",
                    type(exc).__name__,
                    tentativa + 1,
                    self._tentativas,
                )
                self._espera(ATRASOS_TENTATIVA[tentativa])
                continue

            if resposta.status_code == 503:
                ultimo_erro = ServidorIndisponivel("HTTP 503")
                if tentativa + 1 >= self._tentativas:
                    break
                logger.warning(
                    "EpochDB indisponível (503), tentativa %s/%s",
                    tentativa + 1,
                    self._tentativas,
                )
                self._espera(ATRASOS_TENTATIVA[tentativa])
                continue

            return self._interpretar(resposta)

        if isinstance(ultimo_erro, ServidorIndisponivel):
            raise ultimo_erro
        raise ServidorIndisponivel(type(ultimo_erro).__name__) from ultimo_erro

    def _interpretar(self, resposta: httpx.Response) -> dict[str, Any]:
        """Mapeia status HTTP nas exceções do contrato (sem retry em 4xx)."""
        if resposta.status_code == 403:
            raise TenantDesconhecido(self._tenant_id)
        if resposta.status_code == 400:
            raise ValidacaoEpochDB(_detalhe_erro(resposta))
        if resposta.status_code >= 400:
            raise ServidorIndisponivel(f"HTTP {resposta.status_code}")
        try:
            dados = resposta.json()
        except ValueError as exc:
            raise ValidacaoEpochDB("resposta sem JSON") from exc
        return dados if isinstance(dados, dict) else {"memories": dados}

    @staticmethod
    def _memorias(dados: dict[str, Any]) -> list[MemoriaEpochDB]:
        brutas = dados.get("memories") or []
        return [_normalizar_memoria(item) for item in brutas if isinstance(item, dict)]

    def buscar_adaptativo(
        self,
        consulta: str,
        *,
        limite: int = 5,
        contexto_janela: int = 0,
    ) -> list[MemoriaEpochDB]:
        """Consulta adaptativa via /adaptive_query do EpochDB 1.14.x.

        O AdaptiveRouter escolhe automaticamente a melhor estratégia de
        recuperação (vetorial, grafo, BM25, híbrido) com base na consulta.
        """
        return self._memorias(
            self._post(
                "/adaptive_query",
                {
                    "query": consulta,
                    "k": limite,
                    "context_window": contexto_janela,
                },
            )
        )


def _detalhe_erro(resposta: httpx.Response) -> str:
    """Extrai só o campo ``erro`` da resposta (nunca o corpo completo)."""
    try:
        dados = resposta.json()
    except ValueError:
        return f"HTTP {resposta.status_code}"
    if isinstance(dados, dict):
        return str(dados.get("erro") or dados.get("error") or f"HTTP {resposta.status_code}")
    return f"HTTP {resposta.status_code}"


def _normalizar_memoria(item: dict[str, Any]) -> MemoriaEpochDB:
    """Converte o JSON serializado pelo upstream no formato comum de busca."""
    return MemoriaEpochDB(
        id=str(item.get("id") or item.get("atom_id") or ""),
        text=_texto_da_memoria(item),
        metadata=dict(item.get("metadata") or {}),
        triples=tuple(tuple(tripla) for tripla in (item.get("triples") or [])),
    )


def _texto_da_memoria(item: dict[str, Any]) -> str:
    direto = item.get("text")
    if isinstance(direto, str):
        return direto

    payload = item.get("payload")
    if isinstance(payload, str):
        return payload
    if isinstance(payload, dict):
        valor = payload.get("value") or payload.get("description") or ""
        return str(valor)
    return "" if payload is None else str(payload)
