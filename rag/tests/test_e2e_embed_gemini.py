# TRACE: 008-alta-coesao-baixo-acoplamento | E2E de embeddings B2 com Gemini governado (T021). | sha256:1d2275ab
"""E2E de embeddings B2 com Gemini governado (T021).

Governança no proxy: com decisão positiva da política corporativa o app
**envia** o conteúdo ao Gemini (mockado) pela view ``POST /internal/embed``;
sem decisão, nenhuma requisição sai — o bloqueio acontece antes de resolver
segredo ou tocar rede. O segredo do provedor vive só no app: não aparece na
resposta, em log, na trilha de auditoria nem no env do serviço (modo
embarcado, EpochDB no mesmo processo).
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any

import httpx
import pytest
from django.http import HttpResponse
from django.test import Client, override_settings
from django.urls import reverse

from multi_tenant.models import Tenant
from permissoes.models import SecurityEvent
from rag import config
from rag.models import PoliticaProcessamentoExterno, TenantRagConfig

MODELO_GEMINI = "api_google"
TOKEN = "token-e2e-gemini"
SEGREDO = "chave-secreta-gemini-9f4c"
TEXTO = "Acme Ltda fornece insumos para Beta SA."

pytestmark = pytest.mark.django_db


class _RespostaGemini:
    """Resposta HTTP no formato da API de embeddings do Google."""

    def __init__(self, vetor: list[float]) -> None:
        self._vetor = vetor

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict[str, Any]:
        # um vetor por instância enviada (predictions[0].embeddings)
        return {"predictions": [{"embeddings": self._vetor}]}


class _ClienteGemini:
    """Substituto de ``httpx.AsyncClient``: grava a chamada e responde."""

    def __init__(self, chamadas: list[dict[str, Any]], dimensao: int) -> None:
        self._chamadas = chamadas
        self._dimensao = dimensao

    async def __aenter__(self) -> _ClienteGemini:
        return self

    async def __aexit__(self, *exc: object) -> bool:
        return False

    async def post(
        self,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        json: dict[str, Any] | None = None,
        timeout: float | None = None,
    ) -> _RespostaGemini:
        self._chamadas.append({"url": url, "cabecalhos": dict(headers or {}), "corpo": json})
        return _RespostaGemini([0.01] * self._dimensao)


def _mock_gemini(monkeypatch: pytest.MonkeyPatch, dimensao: int) -> list[dict[str, Any]]:
    """Troca ``httpx.AsyncClient`` por um gravador que responde na ``dimensao``."""
    chamadas: list[dict[str, Any]] = []
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda *args, **kwargs: _ClienteGemini(chamadas, dimensao),
    )
    return chamadas


@pytest.fixture
def gemini_mockado(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    """Chamadas ao Gemini, com vetores na dimensão do índice.

    O mock devolve a dimensão do índice (``DIMENSAO_VETORIAL``); a
    compatibilidade de dimensão do Gemini real é o risco aberto L-03 —
    aqui se testa a governança, não o modelo.
    """
    return _mock_gemini(monkeypatch, config.DIMENSAO_VETORIAL)


@pytest.fixture
def tenant(db) -> Tenant:
    tenant = Tenant.objects.create(name="Empresa Gemini")
    TenantRagConfig.objects.create(
        tenant=tenant,
        modelo_embeddings=MODELO_GEMINI,
        embedding_api_key=SEGREDO,
    )
    return tenant


def _autorizar_gemini() -> PoliticaProcessamentoExterno:
    return PoliticaProcessamentoExterno.objects.create(
        habilitado=True, provedores_autorizados="gemini"
    )


def _post_embed(tenant: Tenant, **extras: Any) -> HttpResponse:
    corpo: dict[str, Any] = {
        "tenant": str(tenant.id),
        "textos": [TEXTO],
        "consulta": False,
        "index_fingerprint": config.fingerprint_indice(MODELO_GEMINI, config.DIMENSAO_VETORIAL),
    }
    corpo.update(extras)
    with override_settings(RAG_EMBED_TOKEN=TOKEN):
        return Client().post(
            reverse("rag:embed_interno"),
            data=json.dumps(corpo),
            content_type="application/json",
            headers={"X-Embed-Token": TOKEN},
        )


def test_politica_autorizada_envia_conteudo_para_gemini(tenant, gemini_mockado):
    _autorizar_gemini()

    resposta = _post_embed(tenant)

    assert resposta.status_code == 200
    dados = resposta.json()
    assert dados["provedor"] == "api"
    assert dados["modelo"] == MODELO_GEMINI
    assert dados["fingerprint"] == config.fingerprint_indice(
        MODELO_GEMINI, config.DIMENSAO_VETORIAL
    )
    assert len(dados["vetores"][0]) == config.DIMENSAO_VETORIAL

    assert len(gemini_mockado) == 1
    chamada = gemini_mockado[0]
    assert "googleapis.com" in chamada["url"]
    assert chamada["cabecalhos"]["Authorization"] == f"Bearer {SEGREDO}"
    assert chamada["corpo"]["instances"][0]["content"] == TEXTO

    evento = SecurityEvent.objects.get(event_type="processamento_externo_autorizado")
    assert MODELO_GEMINI in evento.action
    assert SEGREDO not in evento.action
    assert SEGREDO not in (evento.reason or "")


def test_politica_negada_bloqueia_antes_de_qualquer_chamada(tenant, gemini_mockado):
    PoliticaProcessamentoExterno.objects.create(habilitado=False, provedores_autorizados="gemini")

    resposta = _post_embed(tenant)

    assert resposta.status_code == 403
    assert resposta.json()["erro"] == "provedor_nao_autorizado"
    assert gemini_mockado == []
    assert SEGREDO not in resposta.text
    evento = SecurityEvent.objects.get(event_type="processamento_externo_negado")
    assert "provedor=google" in evento.action
    assert SEGREDO not in (evento.reason or "")


def test_segredo_fica_no_app_fora_de_resposta_log_auditoria_e_env(tenant, gemini_mockado, caplog):
    _autorizar_gemini()
    caplog.set_level(logging.DEBUG)

    resposta = _post_embed(tenant)

    assert resposta.status_code == 200
    assert SEGREDO not in resposta.text
    assert gemini_mockado, "política autorizada deveria ter enviado ao provedor"

    assert all(SEGREDO not in registro.getMessage() for registro in caplog.records)

    assert SEGREDO not in os.environ
    assert all(SEGREDO not in valor for valor in os.environ.values())

    for evento in SecurityEvent.objects.all():
        assert SEGREDO not in evento.action
        assert SEGREDO not in (evento.reason or "")
