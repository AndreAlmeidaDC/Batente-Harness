# TRACE: 008-alta-coesao-baixo-acoplamento | T143 isolamento cache/busca por tenant | sha256:b8c4f2a7
"""Isolamento de cache e busca de embeddings entre PMEs (T143, P0).

Offline: cache nunca cruza credenciais de API, preparo de texto é puro
(sem estado global) e os filtros SQL são parametrizados (camadas não
entram interpoladas). Com banco: duas PMEs indexando e buscando no
pgvector não se cruzam. Execução conjunta na rodada final.
"""

import hashlib

import pytest

from rag import embeddings
from rag.base_vetorial_pgvector import _condicao_escopo, _filtro_escopos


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


# ── Busca: filtros parametrizados (offline) ──────────────────────────


def test_filtro_escopos_parametriza_valores():
    """Valores das camadas ficam nos params, nunca na string SQL."""
    clausula, params = _filtro_escopos(tenant_id="T", camadas=[{"tipo": "empresa"}])
    assert "empresa" not in clausula
    assert "%s" in clausula
    assert params == ["T", "empresa"]


def test_filtro_escopos_neutraliza_injecao():
    """Aspas/SQL no valor não quebram a cláusula (vão como placeholder)."""
    malicioso = "x'; DROP TABLE rag_embeddings;--"
    clausula, params = _filtro_escopos(tenant_id="T", camadas=[{"tipo": malicioso}])
    assert "DROP" not in clausula
    assert malicioso in params
    assert clausula.startswith("(tenant_id = %s")


def test_condicao_escopo_levanta_coluna_fora_da_allowlist():
    with pytest.raises(ValueError, match="nao permitida"):
        _condicao_escopo(tenant_id="T", tipo="empresa", coluna_ruim="1")


# ── Busca: duas PMEs no pgvector (django_db; rodada final) ───────────


def _vetor_1024(texto: str) -> list[float]:
    """Vetor determinístico de 1024 dims por hash (dublê sem modelo)."""
    digest = hashlib.sha256(texto.encode("utf-8")).digest()
    base = [(b / 255.0) - 0.5 for b in digest]
    return [base[i % len(base)] for i in range(1024)]


@pytest.fixture
def vetores_deterministicos(monkeypatch):
    """Dublê de embeddings 1024-dim sem download de modelo."""
    monkeypatch.setattr(
        embeddings,
        "gerar_embedding",
        lambda texto, *, consulta=False, tenant=None: _vetor_1024(texto),
    )
    monkeypatch.setattr(
        embeddings,
        "gerar_embeddings",
        lambda textos, *, consulta=False, batch_size=32, tenant=None: [
            _vetor_1024(t) for t in textos
        ],
    )


@pytest.mark.django_db
def test_duas_pmes_naose_cruzam_na_busca(vetores_deterministicos, usuario_tenant):
    """PME A busca e nunca vê chunks da PME B (e vice-versa)."""
    from multi_tenant.models import Department, Tenant
    from rag.base_vetorial_pgvector import (
        apagar_por_escopo,
        consultar_vetores,
        inserir_chunks,
    )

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
def test_apagar_de_uma_pme_nao_remove_da_outra(vetores_deterministicos, usuario_tenant):
    """Reindexação/limpeza da PME A não apaga o índice da PME B."""
    from multi_tenant.models import Department, Tenant
    from rag.base_vetorial_pgvector import (
        apagar_por_escopo,
        consultar_vetores,
        inserir_chunks,
    )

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
