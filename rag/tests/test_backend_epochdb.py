# TRACE: 008-alta-coesao-baixo-acoplamento | Testes do repositório RAG sobre EpochDB real e namespaces isolados. | sha256:74852d86
"""Testes do repositório RAG sobre EpochDB real e namespaces isolados."""

import json
import sys

import httpx
import pytest
from django.test import override_settings

from rag.services.backend_epochdb import (
    RepositorioRagEpochDB,
    criar_backend_epochdb,
    motivo_bloqueio_modo_embarcado,
)
from rag.services.cliente_epochdb import RemoteEpochDB


def _criar_cliente_http(requisicoes):
    def responder(requisicao):
        dados = json.loads(requisicao.content)
        requisicoes.append(dados)
        vetores = [[1.0, 0.0, 0.0] for _ in dados["textos"]]
        return httpx.Response(
            200,
            json={
                "vetores": vetores,
                "dim": 3,
                "fingerprint": "modelo-local-v1",
            },
            request=requisicao,
        )

    return httpx.Client(transport=httpx.MockTransport(responder))


def _criar_repositorio(diretorio, namespace, requisicoes):
    return RepositorioRagEpochDB(
        diretorio=str(diretorio),
        tenant_id="tenant-a",
        namespace=namespace,
        modelo_embedding="modelo-remoto",
        dimensao=3,
        fingerprint="modelo-local-v1",
        url_embedder="http://app/internal/embed/",
        cliente_http=_criar_cliente_http(requisicoes),
    )


def test_repositorio_define_modo_documento_e_consulta(tmp_path):
    requisicoes = []
    repositorio = _criar_repositorio(tmp_path, "sessao-a", requisicoes)
    try:
        repositorio.guardar("informação desta sessão")
        encontrados = repositorio.buscar("informação desta sessão", limite=5)
    finally:
        repositorio.fechar()

    assert encontrados[0].text == "informação desta sessão"
    assert [requisicao["consulta"] for requisicao in requisicoes] == [False, True]


def test_namespaces_de_sessao_nao_compartilham_memorias(tmp_path):
    requisicoes = []
    sessao_a = _criar_repositorio(tmp_path, "sessao-a", requisicoes)
    sessao_b = _criar_repositorio(tmp_path, "sessao-b", requisicoes)
    try:
        sessao_a.guardar("segredo exclusivo da sessão A")
        sessao_b.guardar("segredo exclusivo da sessão B")

        resultados_a = sessao_a.buscar("segredo exclusivo", limite=10)
        resultados_b = sessao_b.buscar("segredo exclusivo", limite=10)
    finally:
        sessao_a.fechar()
        sessao_b.fechar()

    assert [memoria.text for memoria in resultados_a] == ["segredo exclusivo da sessão A"]
    assert [memoria.text for memoria in resultados_b] == ["segredo exclusivo da sessão B"]


def test_repositorio_recupera_dados_apos_reabertura(tmp_path):
    """Reinício do processo: o flush do close vai ao cold tier e a busca segue íntegra.

    Regressão do bug upstream corrigido em ``epochdb==1.11.2``
    (``search_keyword`` lia linha sem a coluna ``embedding`` e derrubava a
    query com ``KeyError`` logo após um restart).
    """
    requisicoes = []
    aberto = _criar_repositorio(tmp_path, "sessao-a", requisicoes)
    aberto.guardar("dado persistido no parquet")
    aberto.fechar()

    reaberto = _criar_repositorio(tmp_path, "sessao-a", requisicoes)
    try:
        encontrados = reaberto.buscar("dado persistido no parquet", limite=5)
    finally:
        reaberto.fechar()

    assert [memoria.text for memoria in encontrados] == ["dado persistido no parquet"]


# ── T003: seletor de modo e guarda do modo embarcado (M08) ──────────────

ARGUMENTOS = {
    "tenant_id": "11111111-1111-1111-1111-111111111111",
    "namespace": "sessao-a",
    "modelo_embedding": "modelo-local-v1",
    "dimensao": 3,
    "fingerprint": "modelo-local-v1",
    "url_embedder": "http://app/internal/embed/",
}


def test_criador_escolhe_modo_remoto_quando_url_esta_setada():
    with override_settings(EPOCHDB_URL="http://epochdb:8080"):
        backend = criar_backend_epochdb(**ARGUMENTOS)

    try:
        assert isinstance(backend, RemoteEpochDB)
    finally:
        backend.fechar()


def test_criador_escolhe_modo_embarcado_com_url_vazia(tmp_path):
    with override_settings(EPOCHDB_URL=""):
        backend = criar_backend_epochdb(**ARGUMENTOS, diretorio=tmp_path)

    try:
        assert isinstance(backend, RepositorioRagEpochDB)
    finally:
        backend.fechar()


def test_runserver_e_testes_permitem_modo_embarcado():
    assert motivo_bloqueio_modo_embarcado(argv=["manage.py", "runserver"], env={}) is None


def test_gunicorn_multiprocesso_recusa_modo_embarcado():
    motivo = motivo_bloqueio_modo_embarcado(
        argv=["/venv/bin/gunicorn", "harness_base_pme.wsgi", "--workers", "4"], env={}
    )

    assert motivo is not None
    assert "workers" in motivo


def test_web_concurrency_do_container_tambem_bloqueia():
    motivo = motivo_bloqueio_modo_embarcado(argv=["manage.py"], env={"WEB_CONCURRENCY": "4"})

    assert motivo is not None


def test_celery_worker_recusa_modo_embarcado():
    motivo = motivo_bloqueio_modo_embarcado(
        argv=["/venv/bin/celery", "-A", "harness_base_pme", "worker", "-l", "info"], env={}
    )

    assert motivo is not None
    assert "celery" in motivo


def test_criador_falha_alto_quando_o_processo_nao_pode_embutir(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["gunicorn", "harness_base_pme.wsgi", "--workers", "4"])
    with override_settings(EPOCHDB_URL=""):
        with pytest.raises(ValueError, match="bloqueado"):
            criar_backend_epochdb(**ARGUMENTOS, diretorio="/tmp/epochdb-teste")
