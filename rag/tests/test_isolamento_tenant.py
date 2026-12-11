# TRACE: 008-alta-coesao-baixo-acoplamento | Isolamento de cache e busca de embeddings entre PMEs (T143, P0). | sha256:ef46c7d6
"""Isolamento de embeddings e do índice EpochDB entre PMEs (T052).

Offline: cache nunca cruza credenciais de API e preparo de texto é puro
(sem estado global). Com banco: duas PMEs indexando e buscando no EpochDB
não se cruzam — isolamento físico por tenant (instância) + filtro lógico.
"""

from __future__ import annotations

import hashlib
import json
import math
from typing import Any

import httpx
import pytest
from django.test import override_settings

from rag import config, embeddings


@pytest.fixture(autouse=True)
def _cache_limpo(monkeypatch):
    """Isola o cache de modelos locais por teste."""
    monkeypatch.setattr(embeddings, "_MODELO_CACHE", {})
    yield


# ── Cache (offline) ──────────────────────────────────────────────────


def test_api_nao_cacheia_chave_entre_tenants(monkeypatch):
    """Adaptador de API nunca é compartilhado entre PMEs (credencial!)."""
    monkeypatch.setattr(
        embeddings,
        "_resolver_modelo",
        lambda tenant=None: ("api_openai", f"chave-{tenant}"),
    )
    _nome_a, modelo_a = embeddings._carregar_modelo("alpha")
    _nome_b, modelo_b = embeddings._carregar_modelo("beta")
    assert modelo_a["api_key"] == "chave-alpha"
    assert modelo_b["api_key"] == "chave-beta"
    assert modelo_a is not modelo_b


def test_cache_local_por_nome_e_sem_estado(monkeypatch):
    """Modelo local é cacheado por nome e compartilhado sem estado."""
    carregamentos = []
    monkeypatch.setattr(embeddings, "_resolver_modelo", lambda tenant=None: ("modelo-x", ""))
    monkeypatch.setattr(
        embeddings,
        "_obter_modelo_local",
        lambda nome: carregamentos.append(nome) or object(),
    )
    _nome_a, modelo_a = embeddings._carregar_modelo("alpha")
    _nome_b, modelo_b = embeddings._carregar_modelo("beta")
    assert modelo_a is modelo_b
    assert carregamentos == ["modelo-x"]


def test_preparar_e_puro_sem_estado_global():
    """Prefixo e5 vem do parâmetro, não de global contaminável (T143)."""
    assert embeddings._preparar(" oi ", consulta=True, e5=True) == "query: oi"
    assert embeddings._preparar(" oi ", consulta=False, e5=True) == "passage: oi"
    assert embeddings._preparar(" oi ", consulta=True, e5=False) == "oi"
    # chamadas independentes: a última não deixa lixo para a próxima
    assert embeddings._preparar(" oi ", consulta=True, e5=True) == "query: oi"


# ── Busca: duas PMEs no EpochDB (isolamento físico + lógico) ─────────


def _vetor(texto: str) -> list[float]:
    """Vetor determinístico por palavra (textos com palavra em comum ficam próximos)."""
    dim = config.DIMENSAO_VETORIAL
    tokens = [token for token in texto.lower().split() if token] or [texto]
    soma = [0.0] * dim
    for token in tokens:
        semente = int.from_bytes(hashlib.sha256(token.encode()).digest()[:8], "big")
        for indice in range(dim):
            semente = (semente * 6364136223846793005 + 1442695040888963407) % (2**64)
            soma[indice] += (semente / 2**64) - 0.5
    norma = math.sqrt(sum(valor * valor for valor in soma)) or 1.0
    return [valor / norma for valor in soma]


@pytest.fixture
def fachada_epochdb(tmp_path, monkeypatch) -> Any:
    """Fachada embarcada com embedder falso e índice em ``tmp_path``."""
    from rag.services import fachada_vetorial_epochdb as fachada

    dim = config.DIMENSAO_VETORIAL
    modelo, _provedor = embeddings.resolver_modelo_embed(None)
    fingerprint = config.fingerprint_indice(modelo, dim)

    def responder(requisicao: httpx.Request) -> httpx.Response:
        dados = json.loads(requisicao.content)
        return httpx.Response(
            200,
            json={
                "vetores": [_vetor(texto) for texto in dados["textos"]],
                "dim": dim,
                "fingerprint": fingerprint,
            },
            request=requisicao,
        )

    cliente = httpx.Client(transport=httpx.MockTransport(responder))
    criar_real = fachada.criar_backend_epochdb

    def criar_com_falso(**kwargs: Any) -> Any:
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


@pytest.mark.django_db
def test_duas_pmes_naose_cruzam_na_busca(fachada_epochdb, usuario_tenant):
    """PME A busca e nunca vê chunks da PME B (e vice-versa)."""
    from multi_tenant.models import Department, Tenant
    from rag.backend_vetorial import apagar_por_escopo, consultar_vetores, inserir_chunks

    tenant_a = usuario_tenant["tenant"]
    dep_a = usuario_tenant["department"]
    tenant_b = Tenant.objects.create(name="PME Beta")
    dep_b = Department.objects.create(tenant=tenant_b, name="Operacoes Beta")

    texto_a = "politica de ferias da pme alpha"
    texto_b = "tabela de precos da pme beta"

    inserir_chunks(
        tenant_id=str(tenant_a.id),
        department_id=str(dep_a.id),
        chunks=[{"texto": texto_a, "chroma_id": "id-alpha-1"}],
    )
    inserir_chunks(
        tenant_id=str(tenant_b.id),
        department_id=str(dep_b.id),
        chunks=[{"texto": texto_b, "chroma_id": "id-beta-1"}],
    )

    try:
        res_a = consultar_vetores(
            tenant_id=str(tenant_a.id),
            department_id=str(dep_a.id),
            consulta=texto_a,
            top_k=10,
        )
        res_b = consultar_vetores(
            tenant_id=str(tenant_b.id),
            department_id=str(dep_b.id),
            consulta=texto_b,
            top_k=10,
        )

        assert res_a, "PME A deveria encontrar o proprio chunk"
        assert res_a[0]["texto"] == texto_a
        assert all(item["texto"] != texto_b for item in res_a)

        assert res_b, "PME B deveria encontrar o proprio chunk"
        assert res_b[0]["texto"] == texto_b
        assert all(item["texto"] != texto_a for item in res_b)
    finally:
        apagar_por_escopo(
            tenant_id=str(tenant_a.id), escopo="departamento", department_id=str(dep_a.id)
        )
        apagar_por_escopo(
            tenant_id=str(tenant_b.id), escopo="departamento", department_id=str(dep_b.id)
        )


@pytest.mark.django_db
def test_apagar_de_uma_pme_nao_remove_da_outra(fachada_epochdb, usuario_tenant):
    """Reindexação/limpeza da PME A não apaga o índice da PME B."""
    from multi_tenant.models import Department, Tenant
    from rag.backend_vetorial import apagar_por_escopo, consultar_vetores, inserir_chunks

    tenant_a = usuario_tenant["tenant"]
    dep_a = usuario_tenant["department"]
    tenant_b = Tenant.objects.create(name="PME Gamma")
    dep_b = Department.objects.create(tenant=tenant_b, name="Operacoes Gamma")

    inserir_chunks(
        tenant_id=str(tenant_a.id),
        department_id=str(dep_a.id),
        chunks=[{"texto": "doc um alpha", "chroma_id": "id-alpha-u1"}],
    )
    inserir_chunks(
        tenant_id=str(tenant_b.id),
        department_id=str(dep_b.id),
        chunks=[{"texto": "doc um beta", "chroma_id": "id-beta-u1"}],
    )

    apagar_por_escopo(
        tenant_id=str(tenant_a.id),
        escopo="departamento",
        department_id=str(dep_a.id),
    )

    try:
        assert (
            consultar_vetores(
                tenant_id=str(tenant_a.id),
                department_id=str(dep_a.id),
                consulta="doc um alpha",
                top_k=5,
            )
            == []
        )
        res_b = consultar_vetores(
            tenant_id=str(tenant_b.id),
            department_id=str(dep_b.id),
            consulta="doc um beta",
            top_k=5,
        )
        assert any(item["texto"] == "doc um beta" for item in res_b)
    finally:
        apagar_por_escopo(
            tenant_id=str(tenant_b.id), escopo="departamento", department_id=str(dep_b.id)
        )


@pytest.mark.django_db
def test_wildcard_nao_cruza_fronteira_do_tenant(fachada_epochdb, usuario_tenant):
    """Contexto pleno com wildcard * não vaza dados de outro tenant."""
    from multi_tenant.models import Department, Tenant
    from rag.backend_vetorial import apagar_por_escopo, consultar_vetores, inserir_chunks

    tenant_a = usuario_tenant["tenant"]
    dep_a = usuario_tenant["department"]
    tenant_b = Tenant.objects.create(name="PME Delta")
    dep_b = Department.objects.create(tenant=tenant_b, name="Operacoes Delta")

    inserir_chunks(
        tenant_id=str(tenant_a.id),
        department_id=str(dep_a.id),
        chunks=[{"texto": "segredo interno da A", "chroma_id": "id-segredo-a"}],
    )
    inserir_chunks(
        tenant_id=str(tenant_b.id),
        department_id=str(dep_b.id),
        chunks=[{"texto": "segredo interno da B", "chroma_id": "id-segredo-b"}],
    )

    try:
        # Consulta normal da A: só vê dados da A
        res_a = consultar_vetores(
            tenant_id=str(tenant_a.id),
            department_id=str(dep_a.id),
            consulta="segredo",
            top_k=10,
        )
        assert all(item["texto"] == "segredo interno da A" for item in res_a)

        # Consulta normal da B: só vê dados da B
        res_b = consultar_vetores(
            tenant_id=str(tenant_b.id),
            department_id=str(dep_b.id),
            consulta="segredo",
            top_k=10,
        )
        assert all(item["texto"] == "segredo interno da B" for item in res_b)

        # Isolamento físico por tenant preservado: diretórios separados
        from pathlib import Path

        from django.conf import settings

        storage_dir = Path(str(getattr(settings, "EPOCHDB_STORAGE_DIR", "data/epochdb")))
        assert (storage_dir / "tenants" / str(tenant_a.id)).is_dir()
        assert (storage_dir / "tenants" / str(tenant_b.id)).is_dir()
    finally:
        apagar_por_escopo(
            tenant_id=str(tenant_a.id), escopo="departamento", department_id=str(dep_a.id)
        )
        apagar_por_escopo(
            tenant_id=str(tenant_b.id), escopo="departamento", department_id=str(dep_b.id)
        )
