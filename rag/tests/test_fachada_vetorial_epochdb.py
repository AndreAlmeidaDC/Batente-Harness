# TRACE: 008-alta-coesao-baixo-acoplamento | Fachada vetorial EpochDB atrás da flag ''RAG_BACKEND=epochdb'' (T023/D-09). | sha256:85dda890
"""Fachada vetorial EpochDB, backend único do RAG (T051, feature 009).

Indexação e recuperação do RAG passam pela fachada EpochDB; sem flags
nem seletor desde a FASE 5. As camadas usam os mesmos namespaces do
``resolver_fontes_recuperacao`` (``empresa``, ``departamento:<id>``,
``agente:<id>``, ``sessao:<ag>:<sessao>``) para que o
``RecuperadorRagEpochDB`` leia exatamente o que o pipeline gravou, com
tenant, agente e sessão isolados.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Iterator
from typing import Any

import httpx
import pytest
from django.test import override_settings

from rag import backend_vetorial, config, embeddings, recuperador
from rag.backend_vetorial import BaseVetorial
from rag.services.recuperador_epochdb import RecuperadorRagEpochDB

pytestmark = pytest.mark.django_db

TENANT_A = "11111111-1111-1111-1111-111111111111"
TENANT_B = "22222222-2222-2222-2222-222222222222"
DEPARTAMENTO = "33333333-3333-3333-3333-333333333333"
AGENTE_1 = "44444444-4444-4444-4444-444444444444"
AGENTE_2 = "55555555-5555-5555-5555-555555555555"
SESSAO_1 = "66666666-6666-6666-6666-666666666666"
SESSAO_2 = "77777777-7777-7777-7777-777777777777"

CAMADA_EMPRESA = {"tipo": "empresa"}
CAMADA_DEPARTAMENTO = {"tipo": "departamento", "department_id": DEPARTAMENTO}
CAMADA_AGENTE_1 = {
    "tipo": "agente",
    "department_id": DEPARTAMENTO,
    "agent_template_id": AGENTE_1,
}
CAMADA_AGENTE_2 = {
    "tipo": "agente",
    "department_id": DEPARTAMENTO,
    "agent_template_id": AGENTE_2,
}


def _vetor(texto: str, dim: int) -> list[float]:
    """Vetor determinístico por palavra (textos com palavra em comum ficam próximos).

    O EpochDB descarta resultados com score < 0, então o embedder falso precisa
    de similaridade léxica real — vetor aleatório por texto não serve.
    """
    tokens = [token for token in texto.lower().split() if token] or [texto]
    soma = [0.0] * dim
    for token in tokens:
        semente = int.from_bytes(hashlib.sha256(token.encode()).digest()[:8], "big")
        for indice in range(dim):
            semente = (semente * 6364136223846793005 + 1442695040888963407) % (2**64)
            soma[indice] += (semente / 2**64) - 0.5
    norma = math.sqrt(sum(valor * valor for valor in soma)) or 1.0
    return [valor / norma for valor in soma]


def _falso_embedder() -> httpx.Client:
    """Embedder falso que ecoa a dimensão e o fingerprint do próprio app."""
    dim = config.DIMENSAO_VETORIAL
    modelo, _provedor = embeddings.resolver_modelo_embed(None)
    fingerprint = config.fingerprint_indice(modelo, dim)

    def responder(requisicao: httpx.Request) -> httpx.Response:
        dados = json.loads(requisicao.content)
        assert dados["index_fingerprint"] == fingerprint, "fingerprint do índice divergente"
        return httpx.Response(
            200,
            json={
                "vetores": [_vetor(texto, dim) for texto in dados["textos"]],
                "dim": dim,
                "fingerprint": fingerprint,
            },
            request=requisicao,
        )

    return httpx.Client(transport=httpx.MockTransport(responder))


@pytest.fixture
def fachada_epochdb(tmp_path, monkeypatch) -> Iterator[Any]:
    """Fachada com embedder falso e índice em ``tmp_path``."""
    from rag.services import fachada_vetorial_epochdb as fachada

    cliente = _falso_embedder()
    criar_real = fachada.criar_backend_epochdb

    def criar_com_falso(**kwargs: Any):
        kwargs["cliente_http"] = cliente
        return criar_real(**kwargs)

    monkeypatch.setattr(fachada, "criar_backend_epochdb", criar_com_falso)
    with override_settings(
        EPOCHDB_URL="",
        EPOCHDB_STORAGE_DIR=str(tmp_path),
        RAG_EMBED_URL="http://app",
    ):
        try:
            yield fachada
        finally:
            fachada.limpar_cache()
    cliente.close()


def _chunk(chroma_id: str, texto: str, origem: str = "docs/base.md") -> dict:
    return {"chroma_id": chroma_id, "texto": texto, "source_reference": origem}


def test_obter_backend_devolve_a_fachada_sem_flag(fachada_epochdb) -> None:
    """T051: sem flags — o backend único é a fachada EpochDB."""
    backend = backend_vetorial.obter_backend()
    assert backend is fachada_epochdb
    assert isinstance(backend, BaseVetorial)


def test_sem_url_do_embedder_falha_acionavel() -> None:
    from rag.services import fachada_vetorial_epochdb as fachada

    with override_settings(
        EPOCHDB_URL="",
        RAG_EMBED_URL="",
    ):
        with pytest.raises(ValueError, match="RAG_EMBED_URL vazio"):
            fachada.repositorio(TENANT_A, "empresa")
        fachada.limpar_cache()


def test_indexa_e_busca_na_camada_de_departamento(fachada_epochdb) -> None:
    texto = "politica de ferias do departamento"
    ids = backend_vetorial.inserir_chunks(
        tenant_id=TENANT_A,
        department_id=DEPARTAMENTO,
        escopo="departamento",
        chunks=[_chunk("chunk-dep-1", texto)],
    )
    assert ids == ["chunk-dep-1"]

    itens = backend_vetorial.consultar_vetores(
        tenant_id=TENANT_A,
        department_id=DEPARTAMENTO,
        consulta=texto,
        top_k=5,
    )
    assert [item["chroma_id"] for item in itens] == ["chunk-dep-1"]
    assert itens[0]["texto"] == texto
    assert itens[0]["escopo"] == "departamento"
    assert itens[0]["source"] == "docs/base.md"

    assert (
        backend_vetorial.consultar_vetores(
            tenant_id=TENANT_A,
            department_id=DEPARTAMENTO,
            consulta="   ",
            top_k=5,
        )
        == []
    )


def test_uniao_de_camadas_segue_as_fontes_e_isola_tenant_e_agente(fachada_epochdb) -> None:
    backend_vetorial.inserir_chunks(
        tenant_id=TENANT_A,
        escopo="empresa",
        chunks=[_chunk("emp-1", "regra unica da empresa")],
    )
    backend_vetorial.inserir_chunks(
        tenant_id=TENANT_A,
        department_id=DEPARTAMENTO,
        escopo="departamento",
        chunks=[_chunk("dep-1", "regra do departamento")],
    )
    backend_vetorial.inserir_chunks(
        tenant_id=TENANT_A,
        department_id=DEPARTAMENTO,
        escopo="agente",
        agent_template_id=AGENTE_1,
        chunks=[_chunk("ag1-1", "regra privada do agente um")],
    )

    def camadas(*filtros: dict) -> list[str]:
        itens = backend_vetorial.consultar_vetores_escopos(
            tenant_id=TENANT_A,
            consulta="regra",
            top_k=10,
            camadas=list(filtros),
        )
        return sorted(item["chroma_id"] for item in itens)

    assert camadas(CAMADA_EMPRESA) == ["emp-1"]
    assert camadas(CAMADA_DEPARTAMENTO) == ["dep-1"]
    assert camadas(CAMADA_AGENTE_1) == ["ag1-1"]
    # camada de outro agente não enxerga a memória do agente um
    assert camadas(CAMADA_AGENTE_2) == []
    # outro tenant não enxerga nada do tenant A
    assert (
        backend_vetorial.consultar_vetores_escopos(
            tenant_id=TENANT_B,
            consulta="regra",
            top_k=10,
            camadas=[CAMADA_EMPRESA, CAMADA_DEPARTAMENTO, CAMADA_AGENTE_1],
        )
        == []
    )


def test_apagar_por_escopo_remove_somente_a_camada(fachada_epochdb) -> None:
    backend_vetorial.inserir_chunks(
        tenant_id=TENANT_A,
        escopo="empresa",
        chunks=[_chunk("emp-1", "regra unica da empresa")],
    )
    backend_vetorial.inserir_chunks(
        tenant_id=TENANT_A,
        department_id=DEPARTAMENTO,
        escopo="departamento",
        chunks=[_chunk("dep-1", "regra do departamento")],
    )

    apagados = backend_vetorial.apagar_por_escopo(tenant_id=TENANT_A, escopo="empresa")
    assert apagados == 1
    assert (
        backend_vetorial.consultar_vetores_escopos(
            tenant_id=TENANT_A, consulta="regra", camadas=[CAMADA_EMPRESA]
        )
        == []
    )
    # a camada de departamento continua intacta
    assert [
        item["chroma_id"]
        for item in backend_vetorial.consultar_vetores(
            tenant_id=TENANT_A,
            department_id=DEPARTAMENTO,
            consulta="regra do departamento",
        )
    ] == ["dep-1"]

    apagados_dep = backend_vetorial.apagar_por_escopo(
        tenant_id=TENANT_A,
        escopo="departamento",
        department_id=DEPARTAMENTO,
    )
    assert apagados_dep == 1
    assert (
        backend_vetorial.listar_chunks_departamento(tenant_id=TENANT_A, department_id=DEPARTAMENTO)
        == []
    )
    assert (
        backend_vetorial.apagar_por_departamento(tenant_id=TENANT_A, department_id=DEPARTAMENTO)
        == 0
    )


def test_recuperador_de_sessao_lê_o_que_a_fachada_grava(fachada_epochdb) -> None:
    backend_vetorial.inserir_chunks(
        tenant_id=TENANT_A,
        department_id=DEPARTAMENTO,
        escopo="agente",
        agent_template_id=AGENTE_1,
        chunks=[_chunk("ag1-1", "regra privada do agente um")],
    )
    sessao = fachada_epochdb.repositorio(TENANT_A, f"sessao:{AGENTE_1}:{SESSAO_1}")
    sessao.guardar(
        "decisao privada da sessao",
        metadados={
            "escopo": "sessao",
            "tipo_escopo": "sessao",
            "session_id": SESSAO_1,
            "agent_template_id": AGENTE_1,
        },
    )

    recuperador_sessao = RecuperadorRagEpochDB(fabrica_repositorio=fachada_epochdb.repositorio)
    encontrados = recuperador_sessao.buscar(
        tenant_id=TENANT_A,
        agente_id=AGENTE_1,
        sessao_id=SESSAO_1,
        departamento_id=DEPARTAMENTO,
        consulta="decisao privada da sessao",
        camadas=["agente"],
        limite=5,
    )
    textos = [resultado.texto for resultado in encontrados]
    assert "decisao privada da sessao" in textos
    assert "regra privada do agente um" in textos
    assert any(
        resultado.fonte == "sessao" and resultado.namespace == f"sessao:{AGENTE_1}:{SESSAO_1}"
        for resultado in encontrados
    )
    assert any(
        resultado.fonte == "agente" and resultado.namespace == f"agente:{AGENTE_1}"
        for resultado in encontrados
    )

    outra_sessao = recuperador_sessao.buscar(
        tenant_id=TENANT_A,
        agente_id=AGENTE_1,
        sessao_id=SESSAO_2,
        departamento_id=DEPARTAMENTO,
        consulta="decisao privada da sessao",
        camadas=["agente"],
        limite=5,
    )
    assert "decisao privada da sessao" not in [r.texto for r in outra_sessao]

    outro_tenant = recuperador_sessao.buscar(
        tenant_id=TENANT_B,
        agente_id=AGENTE_1,
        sessao_id=SESSAO_1,
        departamento_id=DEPARTAMENTO,
        consulta="decisao privada da sessao",
        camadas=["agente"],
        limite=5,
    )
    assert outro_tenant == []


def test_itens_sem_score_passam_pelo_threshold(monkeypatch) -> None:
    """O EpochDB não publica score; o corte por threshold não pode descartá-los."""
    itens = [{"chroma_id": "a", "texto": "sem score", "source": "", "escopo": "empresa"}]
    monkeypatch.setattr(
        recuperador,
        "consultar_vetores_escopos",
        lambda **_kwargs: itens,
    )
    resultado = recuperador.recuperar_chunks_agente(
        agent_template=_agente_falso(),
        consulta="sem score",
        camadas=["empresa"],
        threshold=0.5,
    )
    assert resultado == itens

    monkeypatch.setattr(
        recuperador,
        "consultar_vetores_escopos",
        lambda **_kwargs: [{"chroma_id": "b", "texto": "fraco", "score": 0.1}],
    )
    assert (
        recuperador.recuperar_chunks_agente(
            agent_template=_agente_falso(),
            consulta="fraco",
            camadas=["empresa"],
            threshold=0.5,
        )
        == []
    )


def _agente_falso() -> Any:
    """Agente mínimo com department/tenant/id para ``_camadas_do_agente``."""

    class _Departamento:
        tenant_id = TENANT_A

    class _Agente:
        id = AGENTE_1
        department = _Departamento()
        department_id = DEPARTAMENTO
        rag_camadas = ["empresa"]

    return _Agente()
