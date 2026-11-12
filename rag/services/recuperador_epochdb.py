# TRACE: 008-alta-coesao-baixo-acoplamento | Orquestra a recuperação vetorial e de grafo entre namespaces EpochDB. | sha256:044dee48
"""Orquestra a recuperação vetorial e de grafo entre namespaces EpochDB."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Protocol

from rag.services.escopo_epochdb import FonteRecuperacao, resolver_fontes_recuperacao

logger = logging.getLogger(__name__)


class ProtocoloRepositorioEpochDB(Protocol):
    """Operações mínimas necessárias de um repositório de namespace."""

    def buscar(
        self,
        consulta: str,
        *,
        limite: int = 5,
        filtros: dict[str, Any] | None = None,
    ) -> list[Any]: ...


@dataclass(frozen=True)
class MemoriaRecuperada:
    """Memória retornada com a fonte necessária para auditoria e citação."""

    id: str
    texto: str
    fonte: str
    namespace: str
    metadados: dict[str, Any]
    triplas: tuple[tuple[str, str, str], ...]


class RecuperadorRagEpochDB:
    """Consulta apenas namespaces autorizados e preserva a proveniência."""

    def __init__(
        self,
        *,
        fabrica_repositorio: Callable[[str, str], ProtocoloRepositorioEpochDB],
        resolver_fontes: Callable[..., list[FonteRecuperacao]] = resolver_fontes_recuperacao,
        ao_recuperar: Callable[[Any], None] | None = None,
    ) -> None:
        self._fabrica_repositorio = fabrica_repositorio
        self._resolver_fontes = resolver_fontes
        self._ao_recuperar = ao_recuperar

    def buscar(
        self,
        *,
        tenant_id: str,
        agente_id: str,
        sessao_id: str,
        departamento_id: str | None,
        consulta: str,
        camadas: list[str] | None,
        limite: int = 5,
    ) -> list[MemoriaRecuperada]:
        """Recupera de memória privada e das camadas compartilhadas autorizadas.

        O EpochDB não retorna score público comparável entre namespaces. Por
        isso, preserva a ordem local de cada fonte e intercala por posição.
        """
        if limite <= 0 or not consulta.strip():
            return []

        inicio = time.perf_counter()
        fontes = self._resolver_fontes(
            tenant_id=tenant_id,
            agente_id=agente_id,
            sessao_id=sessao_id,
            departamento_id=departamento_id,
            camadas=camadas,
        )
        resultados_por_fonte: list[list[MemoriaRecuperada]] = []
        ids_vistos: set[tuple[str, str]] = set()

        for fonte in fontes:
            repositorio = self._fabrica_repositorio(tenant_id, fonte.namespace)
            memorias = repositorio.buscar(
                consulta,
                limite=limite,
                filtros=fonte.filtros,
            )
            resultados_fonte = []
            for memoria in memorias:
                chave = (fonte.namespace, str(memoria.id))
                if chave in ids_vistos:
                    continue
                ids_vistos.add(chave)
                resultados_fonte.append(
                    MemoriaRecuperada(
                        id=str(memoria.id),
                        texto=str(memoria.text),
                        fonte=fonte.nome,
                        namespace=fonte.namespace,
                        metadados=dict(memoria.metadata or {}),
                        triplas=tuple(tuple(tripla) for tripla in (memoria.triples or [])),
                    )
                )
            resultados_por_fonte.append(resultados_fonte)

        resultados = []
        posicao = 0
        while len(resultados) < limite:
            adicionou = False
            for resultados_fonte in resultados_por_fonte:
                if posicao < len(resultados_fonte):
                    resultados.append(resultados_fonte[posicao])
                    adicionou = True
                    if len(resultados) == limite:
                        break
            if not adicionou:
                break
            posicao += 1

        self._auditar(
            tenant_id=tenant_id,
            agente_id=agente_id,
            sessao_id=sessao_id,
            consulta=consulta,
            fontes=fontes,
            resultados=resultados,
            latencia_ms=(time.perf_counter() - inicio) * 1000.0,
        )
        return resultados

    def _auditar(
        self,
        *,
        tenant_id: str,
        agente_id: str,
        sessao_id: str,
        consulta: str,
        fontes: list[FonteRecuperacao],
        resultados: list[MemoriaRecuperada],
        latencia_ms: float,
    ) -> None:
        """Emite o evento de auditoria (T025); falha no hook nunca quebra."""
        if self._ao_recuperar is None:
            return
        try:
            from rag.services.auditoria_rag import registrar_recuperacao

            registrar_recuperacao(
                tenant_id=tenant_id,
                agente_id=agente_id,
                sessao_id=sessao_id,
                consulta=consulta,
                decisao_politica="recuperacao_epochdb",
                modelo="",
                fingerprint="",
                fontes=tuple(fonte.nome for fonte in fontes),
                ids_resultado=tuple(resultado.id for resultado in resultados),
                latencia_ms=latencia_ms,
                status="ok",
                emissor=self._ao_recuperar,
            )
        except Exception:  # noqa: BLE001
            logger.warning("Hook de auditoria RAG falhou sem quebrar a busca", exc_info=True)
