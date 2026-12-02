# TRACE: 008-alta-coesao-baixo-acoplamento | Avaliação offline da recuperação EpochDB com corpus versionado (T024). | sha256:ebcc198b
"""Avaliação offline da recuperação EpochDB com corpus versionado (T024).

Métricas determinísticas sobre qualquer ``BackendRAG`` (vetor + grafo):

- ``Recall@k`` médio, ``MRR`` e ``nDCG`` médio por consulta;
- ``precisão de fontes`` (fração de resultados cuja fonte está entre as
  esperadas do caso — citações auditáveis);
- ``p95`` da latência de busca por consulta;
- ``proveniência/confiança do grafo`` (todo resultado precisa de fonte e
  triplas com confiança >= mínima do caso);
- ``paridade`` entre dois backends (fachada nova × store antigo) antes de
  remover ChromaDB/pgvector/Neo4j.

Sem rede, sem modelo e sem dependência numérica externa: o relógio é
injetável para testes determinísticos.
"""

from __future__ import annotations

import json
import math
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class CasoAvaliacao:
    """Consulta representativa com gabarito versionado."""

    consulta: str
    relevantes: tuple[str, ...]
    fontes_esperadas: tuple[str, ...] = ()
    confianca_minima_triplas: float = 0.5


@dataclass(frozen=True)
class DivergenciaParidade:
    """Consulta em que dois backends devolveram conjuntos diferentes."""

    consulta: str
    ids_a: tuple[str, ...]
    ids_b: tuple[str, ...]


@dataclass(frozen=True)
class RelatorioAvaliacao:
    """Métricas agregadas de uma rodada de avaliação."""

    versao_corpus: str
    total_casos: int
    recall_medio: float
    mrr: float
    ndcg_medio: float
    precisao_fontes: float
    p95_ms: float
    proveniencia_ok: bool
    pendencias: tuple[str, ...] = ()


def carregar_corpus(caminho: str | Path) -> list[CasoAvaliacao]:
    """Carrega o corpus versionado de avaliação (JSON com versão + casos)."""
    dados = json.loads(Path(caminho).read_text(encoding="utf-8"))
    return [
        CasoAvaliacao(
            consulta=str(caso["consulta"]),
            relevantes=tuple(str(rid) for rid in caso["relevantes"]),
            fontes_esperadas=tuple(str(f) for f in caso.get("fontes_esperadas", ())),
            confianca_minima_triplas=float(caso.get("confianca_minima_triplas", 0.5)),
        )
        for caso in dados["casos"]
    ]


def versao_corpus(caminho: str | Path) -> str:
    """Versão declarada do corpus (para amarrar o relatório ao fixture)."""
    dados = json.loads(Path(caminho).read_text(encoding="utf-8"))
    return str(dados["versao"])


def _recall(relevantes: Sequence[str], retornados: Sequence[str], limite: int) -> float:
    if not relevantes:
        return 1.0
    vistos = set(retornados[:limite])
    acertos = sum(1 for rid in relevantes if rid in vistos)
    return acertos / len(relevantes)


def _reciprocal_rank(relevantes: Sequence[str], retornados: Sequence[str]) -> float:
    alvos = set(relevantes)
    for posicao, rid in enumerate(retornados, start=1):
        if rid in alvos:
            return 1.0 / posicao
    return 0.0


def _dcg(relevantes: Sequence[str], retornados: Sequence[str], limite: int) -> float:
    alvos = set(relevantes)
    pontuacao = 0.0
    for posicao, rid in enumerate(retornados[:limite], start=1):
        if rid in alvos:
            pontuacao += 1.0 / math.log2(posicao + 1)
    return pontuacao


def _ndcg(relevantes: Sequence[str], retornados: Sequence[str], limite: int) -> float:
    ideal = _dcg(relevantes, list(relevantes), limite)
    if ideal == 0.0:
        return 1.0
    return _dcg(relevantes, retornados, limite) / ideal


def _percentil(valores: Sequence[float], percentil: float) -> float:
    if not valores:
        return 0.0
    ordenados = sorted(valores)
    indice = min(len(ordenados) - 1, int(math.ceil(percentil / 100.0 * len(ordenados))) - 1)
    return ordenados[max(0, indice)]


def _fonte_da_memoria(memoria: Any) -> str:
    metadados = getattr(memoria, "metadata", None) or {}
    if isinstance(metadados, Mapping):
        for chave in ("fonte", "source", "origem"):
            valor = metadados.get(chave)
            if valor:
                return str(valor)
    return ""


def _triplas_da_memoria(memoria: Any) -> Sequence[Any]:
    triplas = getattr(memoria, "triples", None) or []
    metadados = getattr(memoria, "metadata", None) or {}
    if not triplas and isinstance(metadados, Mapping):
        triplas = metadados.get("triples", []) or []
    return triplas


def _confianca_da_tripla(tripla: Any, metadados: Mapping) -> float | None:
    if isinstance(metadados, Mapping):
        for chave in ("confianca", "confidence"):
            valor = metadados.get(chave)
            if isinstance(valor, (int, float)):
                return float(valor)
    if isinstance(tripla, Mapping):
        for chave in ("confianca", "confidence"):
            valor = tripla.get(chave)
            if isinstance(valor, (int, float)):
                return float(valor)
    return None


def avaliar_backend(
    backend: Any,
    casos: Sequence[CasoAvaliacao],
    *,
    limite: int = 5,
    versao: str = "",
    relogio: Callable[[], float] | None = None,
) -> RelatorioAvaliacao:
    """Avalia um backend nos casos do corpus e agrega as métricas.

    Args:
        backend: implementação de ``BackendRAG`` (ou falso com ``buscar``).
        casos: gabarito versionado do corpus.
        limite: k do Recall@k/nDCG e limite passado ao ``buscar``.
        versao: versão do corpus para o relatório.
        relogio: fonte de tempo em segundos (default: ``time.perf_counter``).

    Returns:
        Relatório agregado com recall/MRR/nDCG, precisão de fontes, p95 e
        verificação de proveniência/confiança das triplas.
    """
    agora = relogio or time.perf_counter
    recalls: list[float] = []
    rrs: list[float] = []
    ndcgs: list[float] = []
    latencias_ms: list[float] = []
    acertos_fonte = 0
    total_resultados = 0
    pendencias: list[str] = []

    for caso in casos:
        inicio = agora()
        memorias = backend.buscar(caso.consulta, limite=limite)
        latencias_ms.append((agora() - inicio) * 1000.0)
        ids = [str(getattr(memoria, "id", "")) for memoria in memorias]
        recalls.append(_recall(caso.relevantes, ids, limite))
        rrs.append(_reciprocal_rank(caso.relevantes, ids))
        ndcgs.append(_ndcg(caso.relevantes, ids, limite))
        for memoria in memorias:
            total_resultados += 1
            fonte = _fonte_da_memoria(memoria)
            if not fonte:
                pendencias.append(f"proveniencia ausente na consulta {caso.consulta!r}")
            elif not caso.fontes_esperadas or fonte in caso.fontes_esperadas:
                acertos_fonte += 1
            metadados = getattr(memoria, "metadata", None) or {}
            for tripla in _triplas_da_memoria(memoria):
                confianca = _confianca_da_tripla(
                    tripla, metadados if isinstance(metadados, Mapping) else {}
                )
                if confianca is not None and confianca < caso.confianca_minima_triplas:
                    pendencias.append(
                        f"confianca de tripla abaixo do minimo na consulta {caso.consulta!r}"
                    )

    total = len(casos)
    return RelatorioAvaliacao(
        versao_corpus=versao,
        total_casos=total,
        recall_medio=sum(recalls) / total if total else 0.0,
        mrr=sum(rrs) / total if total else 0.0,
        ndcg_medio=sum(ndcgs) / total if total else 0.0,
        precisao_fontes=(acertos_fonte / total_resultados) if total_resultados else 0.0,
        p95_ms=_percentil(latencias_ms, 95),
        proveniencia_ok=not pendencias,
        pendencias=tuple(pendencias),
    )


def comparar_paridade(
    casos: Sequence[CasoAvaliacao],
    backend_a: Any,
    backend_b: Any,
    *,
    limite: int = 5,
) -> list[DivergenciaParidade]:
    """Compara os conjuntos de IDs de dois backends consulta a consulta.

    Usado como portão antes de remover os stores antigos: divergência aqui
    bloqueia o corte (T030/T040/T050) até a reindexação ser aprovada.

    Returns:
        Lista de divergências (vazia = paridade total no corpus).
    """
    divergencias: list[DivergenciaParidade] = []
    for caso in casos:
        ids_a = tuple(
            str(getattr(m, "id", "")) for m in backend_a.buscar(caso.consulta, limite=limite)
        )
        ids_b = tuple(
            str(getattr(m, "id", "")) for m in backend_b.buscar(caso.consulta, limite=limite)
        )
        if set(ids_a) != set(ids_b):
            divergencias.append(
                DivergenciaParidade(consulta=caso.consulta, ids_a=ids_a, ids_b=ids_b)
            )
    return divergencias


__all__ = [
    "CasoAvaliacao",
    "DivergenciaParidade",
    "RelatorioAvaliacao",
    "avaliar_backend",
    "carregar_corpus",
    "comparar_paridade",
    "versao_corpus",
]
