# TRACE: 008-alta-coesao-baixo-acoplamento | Agendamentos automáticos (T174). | sha256:01646bf7
"""Agendamentos automáticos (T174).

Sem serviço de beat no Compose nenhum ``CELERY_BEAT_SCHEDULE`` roda em
produção. Além disso, cada entrada precisa apontar para uma task que
realmente existe (beat falha em runtime com task desconhecida).
"""

from importlib import import_module
from pathlib import Path

import pytest
import yaml
from django.conf import settings


def _compose() -> dict:
    """Estrutura do Compose (fonte de verdade do deploy)."""
    raiz = Path(settings.BASE_DIR)
    return yaml.safe_load((raiz / "docker-compose.yml").read_text(encoding="utf-8"))


def test_compose_tem_servico_de_beat():
    """O beat sobe como serviço próprio, na mesma imagem do worker."""
    beat = _compose()["services"]["celery-beat"]

    assert "beat" in beat["command"]
    assert "--schedule" in beat["command"]
    assert beat["image"] == "harness-base-pme:${HARNESS_VERSION:-latest}"  # tag do release (T195)
    assert beat["depends_on"]["migrate"]["condition"] == "service_completed_successfully"
    assert beat["depends_on"]["celery"]["condition"] == "service_started"


def test_beat_apos_migrations_e_worker_presente():
    """Nenhum agendamento dispara antes do schema pronto."""
    for nome in ("app", "celery", "celery-beat"):
        deps = _compose()["services"][nome]["depends_on"]
        assert deps["migrate"]["condition"] == "service_completed_successfully", nome


@pytest.mark.parametrize("nome_agendamento", sorted(settings.CELERY_BEAT_SCHEDULE))
def test_toda_entrada_do_schedule_aponta_para_task_existente(nome_agendamento):
    """Importa o módulo da task e confirma que o atributo existe."""
    caminho = settings.CELERY_BEAT_SCHEDULE[nome_agendamento]["task"]
    modulo, _, atributo = caminho.rpartition(".")

    assert import_module(modulo), caminho
    assert hasattr(import_module(modulo), atributo), caminho


def test_agendamentos_criticos_presentes():
    """Agendamentos de agente, sweeper e conformidade não podem sumir do beat."""
    tasks = {cfg["task"] for cfg in settings.CELERY_BEAT_SCHEDULE.values()}

    assert "agente_runtime.tasks.executar_agendamentos" in tasks
    assert "agente_runtime.tasks.expirar_sessoes" in tasks
    assert "observabilidade.tasks.compliance_diario" in tasks


def test_compliance_diario_e_diaria():
    """Conformidade LGPD/PL 2338 roda 1x/dia (86400s), como documentado."""
    schedule = settings.CELERY_BEAT_SCHEDULE["compliance-diario"]

    assert schedule["schedule"] == 86400.0


def test_compliance_task_esta_registrada_no_celery():
    """A task de compliance existe com o nome usado no schedule."""
    from observabilidade.tasks import compliance_diario

    assert compliance_diario.name == "observabilidade.tasks.compliance_diario"
    assert compliance_diario.max_retries == 2
