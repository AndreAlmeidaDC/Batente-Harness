# TRACE: 008-alta-coesao-baixo-acoplamento | Healthcheck da aplicacao (T171). | sha256:25eeeeae
"""Healthcheck da aplicacao (T171).

O endpoint ``/health/`` e consumido pelo HEALTHCHECK do Dockerfile e pelo
healthcheck do Compose. Precisa responder 200 sem autenticacao, rejeitar
outros metodos e degradar para 503 quando o banco nao responde.
"""

import json

import pytest
from django.db import OperationalError
from django.test import Client, override_settings
from django.urls import resolve, reverse

from harness_base_pme import views as views_saude


def test_rota_health_resolve_para_a_view():
    """``/health/`` aponta para a view de saude nomeada ``health``."""
    match = resolve("/health/")
    assert match.func is views_saude.health
    assert reverse("health") == "/health/"


@pytest.mark.django_db
def test_health_responde_200_com_banco_disponivel():
    """Com banco respondendo, responde 200 e reporta o check do banco."""
    resposta = Client().get("/health/")

    assert resposta.status_code == 200
    corpo = json.loads(resposta.content)
    assert corpo["status"] == "ok"
    assert corpo["checks"]["database"] == "ok"


@pytest.mark.django_db
def test_health_nao_exige_autenticacao():
    """Acesso anonimo nao redireciona para login (healthcheck nao tem sessao)."""
    resposta = Client().get("/health/")

    assert resposta.status_code == 200
    assert b"login" not in resposta.content.lower()


@pytest.mark.django_db
def test_health_rejeita_post_com_405():
    """Somente GET: metodos de escrita respondem 405."""
    resposta = Client().post("/health/", data={})

    assert resposta.status_code == 405


@pytest.mark.django_db
def test_health_503_quando_o_banco_falha(monkeypatch):
    """Falha de banco vira 503 ``degraded``, sem vazar o erro tecnico."""

    def _cursor_quebrado(*args, **kwargs):
        raise OperationalError("connection refused")

    monkeypatch.setattr(
        views_saude.connections["default"], "cursor", _cursor_quebrado, raising=False
    )

    resposta = Client().get("/health/")

    assert resposta.status_code == 503
    corpo = json.loads(resposta.content)
    assert corpo["status"] == "degraded"
    assert corpo["checks"]["database"] == "erro"
    assert "connection refused" not in resposta.content.decode()


@pytest.mark.django_db
@override_settings(SECURE_SSL_REDIRECT=True, SECURE_REDIRECT_EXEMPT=[r"^health/$"])
def test_health_nao_redireciona_para_https():
    """Com SSL redirect ligado, /health/ e isento e devolve 200 (Docker fala HTTP)."""
    resposta = Client().get("/health/")

    assert resposta.status_code == 200
