# TRACE: 008-alta-coesao-baixo-acoplamento | Janela de migrations antes do trafego (T173). | sha256:2b24c371
"""Invariantes de deploy do docker-compose.

O Compose precisa de: (1) init-data one-shot que corrige permissões do
bind mount ./data para o usuário harness (uid 999) sem rodar o app como
root; (2) migrate one-shot; app/celery/celery-beat só sobem após ambos.
"""

from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parents[2]
COMPOSE = RAIZ / "docker-compose.yml"


def _compose() -> dict:
    """Lê o compose como estrutura (fonte de verdade do deploy)."""
    return yaml.safe_load(COMPOSE.read_text(encoding="utf-8"))


def test_servico_init_data_e_one_shot_seguro():
    """init-data corrige permissões do sandbox como root efêmero (opção A)."""
    init = _compose()["services"]["init-data"]

    assert init["restart"] == "no"
    assert init["user"] == "0:0"
    cmd = " ".join(init["command"]) if isinstance(init["command"], list) else str(init["command"])
    assert "mkdir -p /app/data/sandbox /app/data/locks" in cmd
    assert "chown -R harness:harness /app/data/sandbox /app/data/locks" in cmd
    assert "./data:/app/data:Z" in init.get("volumes", [])
    assert "ports" not in init


def test_servico_migrate_e_one_shot():
    """O serviço de migração roda uma vez e sai (restart desligado)."""
    migrate = _compose()["services"]["migrate"]

    assert migrate["command"] == ["python", "manage.py", "migrate", "--noinput"]
    assert migrate["restart"] == "no"
    assert migrate["depends_on"]["postgres"]["condition"] == "service_healthy"
    assert migrate["depends_on"]["init-data"]["condition"] == "service_completed_successfully"


def test_app_celery_celery_beat_dependem_de_init_e_migrate():
    """Tráfego só depois de permissões e migrations aplicadas com sucesso."""
    servicos = _compose()["services"]

    for nome in ("app", "celery", "celery-beat"):
        deps = servicos[nome]["depends_on"]
        assert deps["init-data"]["condition"] == "service_completed_successfully", nome
        assert deps["migrate"]["condition"] == "service_completed_successfully", nome


def test_servicos_django_compartilham_a_mesma_imagem():
    """Serviços Django usam a mesma tag versionada: um build, um deploy (T195)."""
    servicos = _compose()["services"]

    tags = {servicos[n]["image"] for n in ("app", "celery", "migrate", "celery-beat", "init-data")}
    assert tags == {"harness-base-pme:${HARNESS_VERSION:-latest}"}


def test_migrate_nao_publica_porta():
    """A janela de migração não expõe porta no host."""
    assert "ports" not in _compose()["services"]["migrate"]
