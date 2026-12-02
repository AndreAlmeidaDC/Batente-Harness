# TRACE: 008-alta-coesao-baixo-acoplamento | Testes da view interna ''POST /internal/embed/'' (contrato do embedder proxy). | sha256:b8feb5c4
"""Testes da view interna ``POST /internal/embed/`` (contrato do embedder proxy)."""

from __future__ import annotations

import json

import pytest
from django.test import Client, override_settings
from django.urls import reverse

from rag import config, embeddings
from rag.erros import ModeloEmbeddingInvalido

pytestmark = pytest.mark.django_db


@pytest.fixture
def tenant(db):
    from multi_tenant.models import Tenant

    return Tenant.objects.create(name="Empresa Embed")


def _corpo(tenant, **extra):
    dados = {"tenant": str(tenant.id), "textos": ["chunk um"], "consulta": False}
    dados.update(extra)
    return dados


def _post(corpo, *, headers=None, bruto=None):
    conteudo = bruto if bruto is not None else json.dumps(corpo)
    return Client().post(
        reverse("rag:embed_interno"),
        data=conteudo,
        content_type="application/json",
        **({"headers": headers} if headers else {}),
    )


def _falso_gerar(chamadas=None, vetores=None):
    def gerar(textos, *, consulta=False, tenant=None, **_):
        if chamadas is not None:
            chamadas.append({"textos": textos, "consulta": consulta, "tenant": tenant})
        return vetores if vetores is not None else [[0.0] * config.DIMENSAO_VETORIAL]

    return gerar


def _dev_sem_token(**extras):
    """Ajuste de dev: sem token e ``DEBUG=True`` (pytest-django força DEBUG=False)."""
    return override_settings(RAG_EMBED_TOKEN="", DEBUG=True, **extras)


def _fingerprint_do_indice():
    nome, _provedor = embeddings.resolver_modelo_embed(None)
    return config.fingerprint_indice(nome, config.DIMENSAO_VETORIAL)


def test_sem_token_quando_env_setado_retorna_403(tenant, monkeypatch):
    chamadas = []
    monkeypatch.setattr(embeddings, "gerar_embeddings", _falso_gerar(chamadas))

    with override_settings(RAG_EMBED_TOKEN="segredo-interno"):
        resposta = _post(_corpo(tenant))

    assert resposta.status_code == 403
    assert resposta.json() == {"erro": "token_invalido"}
    assert chamadas == []


def test_token_correto_e_aceito(tenant, monkeypatch):
    monkeypatch.setattr(embeddings, "gerar_embeddings", _falso_gerar())

    with override_settings(RAG_EMBED_TOKEN="segredo-interno"):
        resposta = _post(
            _corpo(tenant),
            headers={"X-Embed-Token": "segredo-interno"},
        )

    assert resposta.status_code == 200


def test_dev_sem_token_setado_nao_exige_header(tenant, monkeypatch):
    monkeypatch.setattr(embeddings, "gerar_embeddings", _falso_gerar())

    with _dev_sem_token():
        resposta = _post(_corpo(tenant))

    assert resposta.status_code == 200


def test_producao_sem_token_setado_falha_fechado(tenant, monkeypatch):
    """Fora de DEBUG a rota só responde com token — custo/egress não viram alvo."""
    chamadas = []
    monkeypatch.setattr(embeddings, "gerar_embeddings", _falso_gerar(chamadas))

    with override_settings(RAG_EMBED_TOKEN="", DEBUG=False):
        resposta = _post(_corpo(tenant))

    assert resposta.status_code == 503
    assert resposta.json() == {"erro": "token_nao_configurado"}
    assert chamadas == []


def test_sucesso_devolve_vetores_provedor_modelo_dim(tenant, monkeypatch):
    chamadas = []
    monkeypatch.setattr(embeddings, "gerar_embeddings", _falso_gerar(chamadas))

    with _dev_sem_token():
        resposta = _post(_corpo(tenant, consulta=True, index_fingerprint=_fingerprint_do_indice()))

    corpo = resposta.json()
    assert resposta.status_code == 200
    assert corpo["vetores"] == [[0.0] * config.DIMENSAO_VETORIAL]
    assert corpo["dim"] == config.DIMENSAO_VETORIAL
    assert corpo["modelo"] == embeddings.resolver_modelo_embed(None)[0]
    assert corpo["provedor"] == "local"
    assert corpo["fingerprint"] == _fingerprint_do_indice()
    assert chamadas[0]["consulta"] is True
    assert chamadas[0]["tenant"].id == tenant.id


@pytest.mark.parametrize(
    "corpo",
    [
        {"textos": ["a"], "consulta": False},
        {"tenant": "x", "textos": [], "consulta": False},
        {"tenant": "x", "textos": ["a"] * 65, "consulta": False},
        {"tenant": "x", "textos": ["a" * 32001], "consulta": False},
        {"tenant": "x", "textos": ["a"], "consulta": "sim"},
        {"tenant": "x", "textos": [1], "consulta": False},
    ],
)
def test_corpo_invalido_retorna_400(tenant, corpo):
    with _dev_sem_token():
        resposta = _post(corpo)

    assert resposta.status_code == 400
    assert "erro" in resposta.json()


def test_json_malformado_retorna_400(tenant):
    with _dev_sem_token():
        resposta = _post(None, bruto="{nao é json")

    assert resposta.status_code == 400


def test_tenant_desconhecido_retorna_400():
    corpo = {
        "tenant": "00000000-0000-0000-0000-000000000000",
        "textos": ["a"],
        "consulta": False,
    }
    with _dev_sem_token():
        resposta = _post(corpo)

    assert resposta.status_code == 400
    assert resposta.json()["erro"] == "tenant_invalido"


def test_fingerprint_divergente_retorna_409(tenant):
    corpo = _corpo(tenant, index_fingerprint="outro-modelo@1024")

    with _dev_sem_token():
        resposta = _post(corpo)

    assert resposta.status_code == 409
    assert resposta.json() == {
        "erro": "indice_incompativel",
        "reindexacao_necessaria": True,
    }


def test_falha_do_provedor_retorna_502(tenant, monkeypatch):
    def estourar(*_args, **_kwargs):
        raise ModeloEmbeddingInvalido("modelo-inexistente")

    monkeypatch.setattr(embeddings, "gerar_embeddings", estourar)

    with _dev_sem_token():
        resposta = _post(_corpo(tenant))

    assert resposta.status_code == 502
    assert resposta.json() == {"erro": "provedor_indisponivel"}


def test_get_e_405():
    resposta = Client().get(reverse("rag:embed_interno"))

    assert resposta.status_code == 405


def test_log_nao_registra_os_textos(tenant, monkeypatch, caplog):
    monkeypatch.setattr(embeddings, "gerar_embeddings", _falso_gerar())

    with _dev_sem_token():
        with caplog.at_level("INFO", logger="rag.views_internal"):
            _post(_corpo(tenant, textos=["segredo do documento"]))

    assert "segredo do documento" not in caplog.text
