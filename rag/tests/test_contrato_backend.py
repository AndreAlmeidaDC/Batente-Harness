# TRACE: 008-alta-coesao-baixo-acoplamento | Contrato ''BackendRAG'' nos dois modos: escrita, busca, dimensão e fingerprint. | sha256:db310bbf
"""Contrato ``BackendRAG`` nos dois modos: escrita, busca, dimensão e fingerprint."""

from __future__ import annotations

import json

import httpx
import pytest
from django.test import override_settings

from rag.services.backend_epochdb import (
    RepositorioRagEpochDB,
    criar_backend_epochdb,
)
from rag.services.cliente_epochdb import RemoteEpochDB

TENANT = "tenant-a"
NAMESPACE = "sessao-a"
DIMENSAO = 3
FINGERPRINT = "modelo-local-v1"
MEMORIA_JSON = {
    "id": "mem-1",
    "payload": "informação gravada no serviço",
    "metadata": {"tenant_id": TENANT, "rag_namespace": NAMESPACE},
    "triples": [],
}


def _falso_embedder(
    dim: int = DIMENSAO,
    fingerprint: str = FINGERPRINT,
    requisicoes: list[dict] | None = None,
) -> httpx.Client:
    """Embedder falso que ecoa dim/fingerprint e registra o payload."""

    def responder(requisicao: httpx.Request) -> httpx.Response:
        dados = json.loads(requisicao.content)
        if requisicoes is not None:
            requisicoes.append(dados)
        vetores = [
            ([1.0, 0.0, 0.0][:dim] or [1.0]) + [0.0] * max(0, dim - 3) for _ in dados["textos"]
        ]
        return httpx.Response(
            200,
            json={"vetores": vetores, "dim": dim, "fingerprint": fingerprint},
            request=requisicao,
        )

    return httpx.Client(transport=httpx.MockTransport(responder))


def _repositorio(tmp_path, cliente_http: httpx.Client) -> RepositorioRagEpochDB:
    return RepositorioRagEpochDB(
        diretorio=str(tmp_path),
        tenant_id=TENANT,
        namespace=NAMESPACE,
        modelo_embedding="modelo-remoto",
        dimensao=DIMENSAO,
        fingerprint=FINGERPRINT,
        url_embedder="http://app/internal/embed/",
        cliente_http=cliente_http,
    )


def test_modo_embarcado_escreve_e_busca_validando_dimensao_e_fingerprint(tmp_path):
    requisicoes: list[dict] = []
    with override_settings(EPOCHDB_URL=""):
        backend = criar_backend_epochdb(
            tenant_id=TENANT,
            namespace=NAMESPACE,
            modelo_embedding="modelo-remoto",
            dimensao=DIMENSAO,
            fingerprint=FINGERPRINT,
            url_embedder="http://app/internal/embed/",
            cliente_http=_falso_embedder(requisicoes=requisicoes),
            diretorio=tmp_path,
        )

    try:
        assert isinstance(backend, RepositorioRagEpochDB)
        identificador = backend.guardar("informação desta sessão")
        encontrados = backend.buscar("informação desta sessão")
    finally:
        backend.fechar()

    assert identificador
    assert encontrados[0].text == "informação desta sessão"
    # cada chamada do índice carrega o próprio fingerprint e o modo
    assert requisicoes[0]["index_fingerprint"] == FINGERPRINT
    assert requisicoes[0]["consulta"] is False
    assert requisicoes[1]["consulta"] is True


def test_indice_rejeita_embedder_com_dimensao_divergente(tmp_path):
    with override_settings(EPOCHDB_URL=""):
        backend = _repositorio(tmp_path, _falso_embedder(dim=DIMENSAO + 1))

    try:
        with pytest.raises(ValueError, match="Dimensão do embedding incompatível"):
            backend.guardar("qualquer texto")
    finally:
        backend.fechar()


def test_indice_rejeita_embedder_com_fingerprint_divergente(tmp_path):
    with override_settings(EPOCHDB_URL=""):
        backend = _repositorio(tmp_path, _falso_embedder(fingerprint="outro-modelo"))

    try:
        with pytest.raises(ValueError, match="Fingerprint do embedding incompatível"):
            backend.guardar("qualquer texto")
    finally:
        backend.fechar()


def test_modo_remoto_escreve_e_busca_pelo_servico():
    respostas = [(200, {"atom_id": "mem-1"}), (200, {"memories": [MEMORIA_JSON]})]
    rotas: list[str] = []

    def responder(requisicao: httpx.Request) -> httpx.Response:
        rotas.append(requisicao.url.path)
        if requisicao.headers.get("x-tenant") != TENANT:
            return httpx.Response(403, json={"erro": "tenant_desconhecido"}, request=requisicao)
        status, dados = respostas.pop(0)
        return httpx.Response(status, json=dados, request=requisicao)

    with override_settings(EPOCHDB_URL="http://epochdb:8080", EPOCHDB_TOKEN=""):
        backend = criar_backend_epochdb(
            tenant_id=TENANT,
            namespace=NAMESPACE,
            cliente_http=httpx.Client(transport=httpx.MockTransport(responder)),
        )

    try:
        assert isinstance(backend, RemoteEpochDB)
        identificador = backend.guardar("informação desta sessão")
        encontrados = backend.buscar("informação desta sessão")
    finally:
        backend.fechar()

    assert identificador == "mem-1"
    assert encontrados[0].text == "informação gravada no serviço"
    assert rotas == ["/remember", "/query"]
