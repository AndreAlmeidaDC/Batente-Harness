# TRACE: 008-alta-coesao-baixo-acoplamento | Testes do contrato HTTP usado pelo embedder remoto do EpochDB. | sha256:469e615b
"""Testes do contrato HTTP usado pelo embedder remoto do EpochDB."""

import json

import httpx
import numpy as np
import pytest

from rag.services.embedder_proxy import EmbedderRemoto, usar_modo_embedding


def _cliente_http(vetores, *, dimensao=3, fingerprint="modelo-v1", status=200):
    requisicoes = []

    def responder(requisicao):
        requisicoes.append(requisicao)
        conteudo = json.loads(requisicao.content)
        resposta = {
            "vetores": vetores[: len(conteudo["textos"])],
            "dim": dimensao,
            "fingerprint": fingerprint,
        }
        return httpx.Response(status, json=resposta, request=requisicao)

    cliente = httpx.Client(transport=httpx.MockTransport(responder))
    return cliente, requisicoes


def test_embedder_envia_tenant_token_e_fingerprint():
    cliente, requisicoes = _cliente_http([[3.0, 0.0, 4.0]])
    embedder = EmbedderRemoto(
        url="http://app/internal/embed/",
        tenant_id="tenant-a",
        dimensao=3,
        fingerprint="modelo-v1",
        token="token-teste",
        cliente=cliente,
    )

    vetor = embedder.encode("texto para indexar")

    requisicao = requisicoes[0]
    assert requisicao.headers["X-Embed-Token"] == "token-teste"
    assert json.loads(requisicao.content) == {
        "tenant": "tenant-a",
        "textos": ["texto para indexar"],
        "consulta": False,
        "index_fingerprint": "modelo-v1",
    }
    assert np.allclose(vetor, [0.6, 0.0, 0.8])


def test_embedder_marca_consulta_e_enfileira_lote_em_uma_requisicao():
    cliente, requisicoes = _cliente_http([[1.0, 0.0, 0.0], [0.0, 2.0, 0.0]])
    embedder = EmbedderRemoto(
        url="http://app/internal/embed/",
        tenant_id="tenant-a",
        dimensao=3,
        fingerprint="modelo-v1",
        cliente=cliente,
    )

    with usar_modo_embedding("consulta"):
        vetores = embedder.encode_batch(["pergunta 1", "pergunta 2"])

    assert len(requisicoes) == 1
    assert json.loads(requisicoes[0].content)["consulta"] is True
    assert vetores.shape == (2, 3)
    assert np.allclose(np.linalg.norm(vetores, axis=1), [1.0, 1.0])


@pytest.mark.parametrize(
    ("is_query", "contexto_esperado"), [(True, "documento"), (False, "consulta")]
)
def test_embedder_respeita_is_query_explicito_do_epochdb(is_query, contexto_esperado):
    """EpochDB 1.14 chama encode(text, is_query=...); o kwarg é obrigatório.

    O valor explícito prevalece sobre o contexto de ``usar_modo_embedding``.
    """
    cliente, requisicoes = _cliente_http([[1.0, 0.0, 0.0]])
    embedder = EmbedderRemoto(
        url="http://app/internal/embed/",
        tenant_id="tenant-a",
        dimensao=3,
        fingerprint="modelo-v1",
        cliente=cliente,
    )

    with usar_modo_embedding(contexto_esperado):
        embedder.encode("texto", is_query=is_query, normalize_embeddings=True)

    assert json.loads(requisicoes[0].content)["consulta"] is is_query


def test_embedder_encode_batch_aceita_is_query():
    cliente, requisicoes = _cliente_http([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]])
    embedder = EmbedderRemoto(
        url="http://app/internal/embed/",
        tenant_id="tenant-a",
        dimensao=3,
        fingerprint="modelo-v1",
        cliente=cliente,
    )

    embedder.encode_batch(["a", "b"], is_query=True)

    assert json.loads(requisicoes[0].content)["consulta"] is True


@pytest.mark.parametrize(
    ("resposta", "dimensao", "fingerprint"),
    [
        ([[1.0, 0.0]], 2, "modelo-v1"),
        ([[1.0, 0.0, 0.0]], 3, "modelo-v2"),
        ([[1.0, 0.0]], 3, "modelo-v1"),
    ],
)
def test_embedder_rejeita_dimensao_ou_fingerprint_incompativel(resposta, dimensao, fingerprint):
    cliente, _ = _cliente_http(
        resposta,
        dimensao=dimensao,
        fingerprint=fingerprint,
    )
    embedder = EmbedderRemoto(
        url="http://app/internal/embed/",
        tenant_id="tenant-a",
        dimensao=3,
        fingerprint="modelo-v1",
        cliente=cliente,
    )

    with pytest.raises(ValueError):
        embedder.encode("texto")


def test_modo_embedding_restabelece_contexto_apos_uso():
    with usar_modo_embedding("consulta"):
        with usar_modo_embedding("documento"):
            pass
        cliente, requisicoes = _cliente_http([[1.0, 0.0, 0.0]])
        embedder = EmbedderRemoto(
            url="http://app/internal/embed/",
            tenant_id="tenant-a",
            dimensao=3,
            fingerprint="modelo-v1",
            cliente=cliente,
        )
        embedder.encode("pergunta")

    assert json.loads(requisicoes[0].content)["consulta"] is True


def test_token_invalido_vira_403_sem_retry():
    """Token recusado pela view → 403 repassado e uma única tentativa."""
    tentativas: list[str] = []

    def responder(requisicao: httpx.Request) -> httpx.Response:
        tentativas.append(requisicao.headers.get("X-Embed-Token", ""))
        return httpx.Response(403, json={"erro": "token_invalido"}, request=requisicao)

    embedder = EmbedderRemoto(
        url="http://app/internal/embed/",
        tenant_id="tenant-a",
        dimensao=3,
        fingerprint="modelo-v1",
        token="antigo",
        cliente=httpx.Client(transport=httpx.MockTransport(responder)),
    )

    with pytest.raises(httpx.HTTPStatusError) as excinfo:
        embedder.encode("texto")

    assert excinfo.value.response.status_code == 403
    assert tentativas == ["antigo"]
