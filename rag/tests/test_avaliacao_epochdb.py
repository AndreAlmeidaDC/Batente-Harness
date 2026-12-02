# TRACE: 008-alta-coesao-baixo-acoplamento | Avaliação offline da recuperação EpochDB (T024). | sha256:b9dc9980
"""Avaliação offline da recuperação EpochDB (T024).

Corpus versionado + métricas determinísticas (Recall@k, MRR, nDCG,
precisão de fontes, p95 de latência, proveniência/confiança do grafo)
e paridade entre backends antes de remover os stores antigos.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class MemoriaFalsa:
    id: str
    text: str
    metadata: dict
    triples: list = field(default_factory=list)


class BackendFalso:
    """BackendRAG mínimo e determinístico para a avaliação."""

    def __init__(self, respostas: dict[str, list[MemoriaFalsa]]) -> None:
        self._respostas = respostas
        self.consultas: list[str] = []

    def buscar(
        self, consulta: str, *, limite: int = 5, filtros: dict | None = None
    ) -> list[MemoriaFalsa]:
        self.consultas.append(consulta)
        return list(self._respostas.get(consulta, [])[:limite])


CORPUS_FIXTURE = Path(__file__).parent / "fixtures" / "corpus_avaliacao_v1.json"


def test_corpus_versionado_existe_e_tem_versao_e_fingerprint():
    corpus = json.loads(CORPUS_FIXTURE.read_text(encoding="utf-8"))
    assert corpus["versao"] == "corpus-avaliacao-v1"
    assert corpus["fingerprint_indice"]
    assert len(corpus["casos"]) >= 3
    for caso in corpus["casos"]:
        assert caso["consulta"].strip()
        assert caso["relevantes"]
        assert caso["fontes_esperadas"]


def test_recall_at_k_mrr_ndcg_em_backend_perfeito():
    from rag.services.avaliacao import avaliar_backend, carregar_corpus

    casos = carregar_corpus(CORPUS_FIXTURE)
    respostas = {
        caso.consulta: [
            MemoriaFalsa(id=rid, text=f"texto {rid}", metadata={"fonte": caso.fontes_esperadas[0]})
            for rid in caso.relevantes
        ]
        for caso in casos
    }
    relatorio = avaliar_backend(BackendFalso(respostas), casos, limite=5)
    assert relatorio.recall_medio == 1.0
    assert relatorio.mrr == 1.0
    assert relatorio.ndcg_medio == 1.0
    assert relatorio.precisao_fontes == 1.0
    assert relatorio.proveniencia_ok is True


def test_recall_parcial_e_p95_medidos():
    from rag.services.avaliacao import avaliar_backend, carregar_corpus

    casos = carregar_corpus(CORPUS_FIXTURE)
    primeiro = casos[0]
    respostas = {
        primeiro.consulta: [
            MemoriaFalsa(id="distrator-1", text="ruido", metadata={"fonte": "x"}),
            MemoriaFalsa(
                id=primeiro.relevantes[0],
                text="ok",
                metadata={"fonte": primeiro.fontes_esperadas[0]},
            ),
        ]
    }
    latencias = {caso.consulta: 10.0 * (indice + 1) for indice, caso in enumerate(casos)}
    marcas = [0.0]
    for caso in casos:
        marcas.append(marcas[-1] + latencias[caso.consulta] / 1000.0)
    # avaliar_backend lê o relógio duas vezes por caso (início/fim).
    leituras = [marcas[0]] + [marca for marca in marcas[1:] for _ in (0, 1)]
    relogio = lambda: leituras.pop(0)  # noqa: E731
    relatorio = avaliar_backend(BackendFalso(respostas), casos, limite=5, relogio=relogio)
    assert 0.0 < relatorio.recall_medio < 1.0
    assert relatorio.mrr == 0.5 / len(casos)
    assert relatorio.p95_ms == max(latencias.values())
    assert relatorio.total_casos == len(casos)


def test_proveniencia_e_confianca_do_grafo_exigidas():
    from rag.services.avaliacao import avaliar_backend, carregar_corpus

    casos = carregar_corpus(CORPUS_FIXTURE)
    caso = casos[0]
    sem_proveniencia = [MemoriaFalsa(id=rid, text="t", metadata={}) for rid in caso.relevantes]
    relatorio = avaliar_backend(BackendFalso({caso.consulta: sem_proveniencia}), [caso], limite=5)
    assert relatorio.proveniencia_ok is False
    assert "proveniencia" in relatorio.pendencias[0].lower()


def test_paridade_detecta_divergencia_entre_backends():
    from rag.services.avaliacao import carregar_corpus, comparar_paridade

    casos = carregar_corpus(CORPUS_FIXTURE)
    caso = casos[0]
    backend_a = BackendFalso(
        {caso.consulta: [MemoriaFalsa(id=caso.relevantes[0], text="a", metadata={})]}
    )
    backend_b = BackendFalso({caso.consulta: [MemoriaFalsa(id="outro-id", text="b", metadata={})]})
    divergencias = comparar_paridade([caso], backend_a, backend_b, limite=5)
    assert len(divergencias) == 1
    assert divergencias[0].consulta == caso.consulta

    backend_c = BackendFalso(
        {caso.consulta: [MemoriaFalsa(id=caso.relevantes[0], text="a", metadata={})]}
    )
    assert comparar_paridade([caso], backend_a, backend_c, limite=5) == []
