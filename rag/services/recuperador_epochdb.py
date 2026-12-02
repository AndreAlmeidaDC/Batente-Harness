# TRACE: 008-alta-coesao-baixo-acoplamento | Orquestra a recuperação vetorial e de grafo entre namespaces EpochDB. | sha256:2efff128
"""Orquestra a recuperação vetorial e de grafo entre namespaces EpochDB."""

from __future__ import annotations

import logging
import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Protocol

from rag.services.escopo_epochdb import FonteRecuperacao, resolver_fontes_recuperacao

logger = logging.getLogger(__name__)

#: Limite máximo de resultados totais (MAX_QUERY_K do EpochDB 1.14.x).
MAX_TOTAL_RESULTS = 50

#: Separa simples para decomposição de query: quebra em vírgula, " e " ou " ou ".
_SEPARADORES_QUERY = re.compile(r"\s*(?:,|\s+e\s+|\s+ou\s+)\s*", re.IGNORECASE)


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
        decompor_query: bool = False,
    ) -> list[MemoriaRecuperada]:
        """Recupera de memória privada e das camadas compartilhadas autorizadas.

        O EpochDB não retorna score público comparável entre namespaces. Por
        isso, preserva a ordem local de cada fonte e intercala por posição.

        ``limite`` é limitado a ``MAX_TOTAL_RESULTS`` (50, alinhado ao
        ``MAX_QUERY_K`` do EpochDB 1.14.x). Quando ``decompor_query`` está
        verdadeiro, a consulta é dividida em sub-consultas e cada uma é
        buscada separadamente (decomposição de query da 1.14.x).
        """
        if limite <= 0 or not consulta.strip():
            return []

        limite_seguro = min(limite, MAX_TOTAL_RESULTS)

        consultas = [consulta]
        if decompor_query:
            partes = [p.strip() for p in _SEPARADORES_QUERY.split(consulta) if p.strip()]
            if len(partes) > 1:
                consultas = partes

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

        for consulta_atual in consultas:
            resultados_por_consulta: list[list[MemoriaRecuperada]] = []
            for fonte in fontes:
                repositorio = self._fabrica_repositorio(tenant_id, fonte.namespace)
                memorias = repositorio.buscar(
                    consulta_atual,
                    limite=limite_seguro,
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
                resultados_por_consulta.append(resultados_fonte)
            resultados_por_fonte.append(resultados_por_consulta)

        resultados = []
        posicao = 0
        while len(resultados) < limite_seguro:
            adicionou = False
            for resultados_consulta in resultados_por_fonte:
                for resultados_fonte in resultados_consulta:
                    if posicao < len(resultados_fonte):
                        resultados.append(resultados_fonte[posicao])
                        adicionou = True
                        if len(resultados) == limite_seguro:
                            break
                if len(resultados) == limite_seguro:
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
