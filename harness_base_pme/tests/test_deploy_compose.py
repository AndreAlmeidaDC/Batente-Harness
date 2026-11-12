# TRACE: 008-alta-coesao-baixo-acoplamento | Janela de migrations antes do trafego (T173). | sha256:64a41e8e
"""Janela de migrations antes do trafego (T173).

O Compose precisa de um servico one-shot que aplique as migrations e
libere `app`/`celery` via ``service_completed_successfully``.
"""

from pathlib import Path

import yaml
from django.conf import settings

RAIZ = Path(settings.BASE_DIR)
COMPOSE = RAIZ / "docker-compose.yml"


def _compose() -> dict:
    """Le o compose como estrutura (fonte de verdade do deploy)."""
    return yaml.safe_load(COMPOSE.read_text(encoding="utf-8"))


def test_servico_migrate_e_one_shot():
    """O servico de migracao roda uma vez e sai (restart desligado)."""
    migrate = _compose()["services"]["migrate"]

    assert migrate["command"] == ["python", "manage.py", "migrate", "--noinput"]
    assert migrate["restart"] == "no"
    assert migrate["depends_on"]["postgres"]["condition"] == "service_healthy"


def test_app_e_celery_so_subem_apos_migrate():
    """Trafego so depois de migration aplicada com sucesso."""
    servicos = _compose()["services"]

    for nome in ("app", "celery"):
        condicao = servicos[nome]["depends_on"]["migrate"]["condition"]
        assert condicao == "service_completed_successfully", nome


def test_app_celery_e_migrate_compartilham_a_mesma_imagem():
    """Os tres servicos usam a mesma tag versionada: um build, um deploy (T195)."""
    servicos = _compose()["services"]

    tags = {servicos[n]["image"] for n in ("app", "celery", "migrate")}
    assert tags == {"harness-base-pme:${HARNESS_VERSION:-latest}"}


def test_celery_beat_usa_a_mesma_imagem():
    """O beat sobe a mesma imagem do app (T174/T195)."""
    servicos = _compose()["services"]

    assert servicos["celery-beat"]["image"] == servicos["app"]["image"]


def test_migrate_nao_publica_porta():
    """A janela de migracao nao expoe porta no host."""
    assert "ports" not in _compose()["services"]["migrate"]
