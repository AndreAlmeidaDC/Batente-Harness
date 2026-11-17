# TRACE: 008-alta-coesao-baixo-acoplamento | Versão do release (T195). | sha256:e8d9c078
"""Versão do release (T195).

O release precisa se identificar: a versão vem do `pyproject.toml` (fonte
única), aparece no healthcheck e é a tag da imagem no Compose.
"""

import re
import tomllib
from pathlib import Path

import pytest
from django.test import Client

from harness_base_pme.versao import DESCONHECIDA, versao_atual

RAIZ = Path(__file__).resolve().parent.parent.parent


def test_versao_vem_do_pyproject():
    """`versao_atual()` devolve exatamente o `version` do pyproject."""
    with (RAIZ / "pyproject.toml").open("rb") as arquivo:
        esperado = tomllib.load(arquivo)["project"]["version"]

    assert versao_atual() == esperado
    assert re.fullmatch(r"\d+\.\d+\.\d+", versao_atual())


def test_versao_esta_documentada_no_env_example():
    """`HARNESS_VERSION` do modelo de ambiente casa com a versão do projeto."""
    with (RAIZ / "pyproject.toml").open("rb") as arquivo:
        esperado = tomllib.load(arquivo)["project"]["version"]

    linhas = (RAIZ / ".env.example").read_text(encoding="utf-8").splitlines()
    declaradas = [
        linha.split("=", 1)[1] for linha in linhas if linha.startswith("HARNESS_VERSION=")
    ]

    assert declaradas == [esperado]


def test_compose_usa_a_tag_versionada():
    """Nenhum serviço fixa `:local`: a tag vem de `HARNESS_VERSION`."""
    import yaml

    servicos = yaml.safe_load((RAIZ / "docker-compose.yml").read_text(encoding="utf-8"))["services"]

    for nome in ("app", "migrate", "celery", "celery-beat"):
        assert servicos[nome]["image"] == "harness-base-pme:${HARNESS_VERSION:-latest}", nome


def test_pyproject_nao_tem_packaging_morto():
    """Aplicação não é pacote: sem `[tool.setuptools]` (T195)."""
    with (RAIZ / "pyproject.toml").open("rb") as arquivo:
        projeto = tomllib.load(arquivo)

    assert "setuptools" not in projeto.get("tool", {})
    assert projeto["tool"]["uv"]["package"] is False


@pytest.mark.django_db
def test_healthcheck_reporta_a_versao():
    """`/health/` identifica o release sem precisar entrar no container (T195)."""
    import json

    resposta = Client().get("/health/")
    corpo = json.loads(resposta.content)

    assert resposta.status_code in (200, 503)  # 503 sem banco no ambiente de teste
    assert corpo["versao"] == versao_atual()
    assert corpo["versao"] != DESCONHECIDA
