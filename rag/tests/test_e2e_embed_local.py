# TRACE: 008-alta-coesao-baixo-acoplamento | E2E de embeddings B2 com modelo local (T020). | sha256:2400d636
# TRACE: 008-alta-coesao-baixo-acoplamento | sha256:00000000
"""E2E de embeddings B2 com modelo local (T020).

Cadeia real, sem vetor fake: view ``POST /internal/embed`` roda
``gerar_embeddings`` com o modelo local do tenant, e o mesmo caminho é
usado pela indexação e pela query do ``RepositorioRagEpochDB`` — dimensão
e fingerprint do índice precisam bater nos dois lados (contrato em
``interfaces/embed-internal.md``).
"""

from __future__ import annotations

import json
import os
import tempfile
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

import httpx
import pytest
from django.core.signals import request_finished, request_started
from django.core.wsgi import get_wsgi_application
from django.db import close_old_connections
from django.test import Client, override_settings
from django.urls import reverse

from multi_tenant.models import Tenant
from rag import config
from rag.models import TenantRagConfig
from rag.services.backend_epochdb import RepositorioRagEpochDB, criar_backend_epochdb

MODELO_LOCAL = "intfloat/multilingual-e5-large"
TOKEN = "token-e2e-local"
TEXTO = "Acme Ltda fornece insumos para Beta SA."


def _modelo_em_cache() -> bool:
    """Detecta o modelo local no cache do fastembed (sem baixar nada).

    O ``fastembed`` baixa ~2,2 GB na primeira carga; num runner de CI isso
    estoura o timeout de 300s e transforma um teste de contrato em gate
    vermelho. O contrato do ``is_query`` é coberto offline em
    ``test_embedder_remoto.py``; este E2E roda quando o modelo já está em
    cache (ou quando ``RAG_E2E_BAIXAR_MODELO=1`` autoriza o download).
    """
    base = os.environ.get("FASTEMBED_CACHE_PATH") or str(
        Path(tempfile.gettempdir()) / "fastembed_cache"
    )
    raiz = Path(base)
    return raiz.is_dir() and any(raiz.rglob("*.onnx"))


_MOTIVO_SEM_MODELO = (
    f"modelo {MODELO_LOCAL} (~2,2 GB) não está em cache. Pré-baixe com "
    '`python -c "from fastembed import TextEmbedding; '
    f"TextEmbedding(model_name='{MODELO_LOCAL}')\"` ou defina "
    "RAG_E2E_BAIXAR_MODELO=1 para deixar o teste baixar (lento)."
)

pytestmark = [
    pytest.mark.django_db,
    pytest.mark.slow,
    pytest.mark.skipif(
        not _modelo_em_cache() and os.environ.get("RAG_E2E_BAIXAR_MODELO") != "1",
        reason=_MOTIVO_SEM_MODELO,
    ),
]


@contextmanager
def sem_fechamento_de_conexao():
    """Mantém viva a conexão do teste durante a requisição WSGI.

    ``request_started``/``request_finished`` ligam ``close_old_connections``,
    que dentro do atomic do pytest-django vê autocommit divergente do
    settings e fecha a conexão — derrubando a transação do teste. É o mesmo
    cuidado do ``Client`` do Django (``django/test/client.py``); em produção
    a requisição não roba transação de teste, então o receiver volta ao
    lugar logo em seguida.
    """
    request_started.disconnect(close_old_connections)
    request_finished.disconnect(close_old_connections)
    try:
        yield
    finally:
        request_started.connect(close_old_connections)
        request_finished.connect(close_old_connections)


@pytest.fixture
def tenant(db):
    tenant = Tenant.objects.create(name="Empresa E2E Local")
    TenantRagConfig.objects.create(tenant=tenant, modelo_embeddings=MODELO_LOCAL)
    return tenant


def _fingerprint() -> str:
    return config.fingerprint_indice(MODELO_LOCAL, config.DIMENSAO_VETORIAL)


def _corpo(**extras) -> dict:
    corpo = {
        "tenant": "",
        "textos": [TEXTO],
        "consulta": False,
        "index_fingerprint": _fingerprint(),
    }
    corpo.update(extras)
    return corpo


def test_view_local_devolve_vetores_dim_e_fingerprint(tenant):
    corpo = _corpo(tenant=str(tenant.id))

    with override_settings(RAG_EMBED_TOKEN=TOKEN):
        resposta = Client().post(
            reverse("rag:embed_interno"),
            data=json.dumps(corpo),
            content_type="application/json",
            headers={"X-Embed-Token": TOKEN},
        )

    assert resposta.status_code == 200
    dados = resposta.json()
    assert dados["provedor"] == "local"
    assert dados["modelo"] == MODELO_LOCAL
    assert dados["dim"] == config.DIMENSAO_VETORIAL
    assert dados["fingerprint"] == _fingerprint()
    assert len(dados["vetores"]) == 1
    assert len(dados["vetores"][0]) == config.DIMENSAO_VETORIAL


def test_view_local_recusa_fingerprint_divergente(tenant):
    corpo = _corpo(tenant=str(tenant.id), index_fingerprint="outro-modelo@1024")

    with override_settings(RAG_EMBED_TOKEN=TOKEN):
        resposta = Client().post(
            reverse("rag:embed_interno"),
            data=json.dumps(corpo),
            content_type="application/json",
            headers={"X-Embed-Token": TOKEN},
        )

    assert resposta.status_code == 409
    assert resposta.json()["erro"] == "indice_incompativel"


def test_indexacao_e_query_locais_compartilham_o_mesmo_indice(tenant, tmp_path):
    # "testserver" é o Host aceito pelo Django em teste (ALLOWED_HOSTS).
    cliente = httpx.Client(
        transport=httpx.WSGITransport(app=get_wsgi_application()),
        base_url="http://testserver",
    )

    with sem_fechamento_de_conexao(), override_settings(RAG_EMBED_TOKEN=TOKEN, EPOCHDB_URL=""):
        backend = criar_backend_epochdb(
            tenant_id=str(tenant.id),
            namespace=f"agente:{uuid4()}",
            modelo_embedding=MODELO_LOCAL,
            dimensao=config.DIMENSAO_VETORIAL,
            fingerprint=_fingerprint(),
            url_embedder="/internal/embed/",
            token_embedder=TOKEN,
            cliente_http=cliente,
            diretorio=tmp_path,
        )

        try:
            assert isinstance(backend, RepositorioRagEpochDB)
            identificador = backend.guardar(
                TEXTO,
                metadados={"documento_id": "doc-e2e"},
                triplas=[("Acme Ltda", "FORNECE", "Beta SA")],
            )
            resultados = backend.buscar("quem fornece insumos para Beta SA?")
        finally:
            backend.fechar()

    assert identificador
    assert resultados
    assert resultados[0].text == TEXTO
