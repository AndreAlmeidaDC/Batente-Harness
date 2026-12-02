# TRACE: 008-alta-coesao-baixo-acoplamento | Testes T126: estados terminais, retry, cancelamento e sweeper de sessões presas. | sha256:bc8a6575
"""Testes T126: estados terminais, retry, cancelamento e sweeper de sessões presas."""

from datetime import timedelta

import pytest
from django.contrib.auth.models import User
from django.utils import timezone

from agente_runtime.models import AgentSession, AgentTemplate
from agente_runtime.services.estado_sessao import (
    expirar_sessoes_presas,
    finalizar_sessao,
    reabrir_para_retry,
)
from multi_tenant.models import Department, Employee, Tenant


@pytest.fixture
def sessao_base(db):
    tenant = Tenant.objects.create(name="Empresa T126")
    dep = Department.objects.create(tenant=tenant, name="TI")
    user = User.objects.create_user(username="t126", password="x")
    emp = Employee.objects.create(user=user, department=dep)
    template = AgentTemplate.objects.create(
        department=dep, name="Agente T126", life_status="PRONTO", created_by=emp
    )
    return AgentSession.objects.create(agent_template=template, employee=emp, status="RUNNING")


@pytest.mark.django_db
def test_finalizar_sessao_transiciona_de_nao_terminal_para_failed(sessao_base):
    ok = finalizar_sessao(sessao_base.id, "FAILED", "retries esgotados")
    sessao_base.refresh_from_db()
    assert ok is True
    assert sessao_base.status == "FAILED"
    assert sessao_base.finished_at is not None
    assert sessao_base.state_data.get("terminal_motivo") == "retries esgotados"


@pytest.mark.django_db
def test_finalizar_sessao_nao_sobrescreve_terminal(sessao_base):
    assert finalizar_sessao(sessao_base.id, "COMPLETED", "encerrada") is True
    sessao_base.refresh_from_db()
    assert sessao_base.status == "COMPLETED"
    assert finalizar_sessao(sessao_base.id, "FAILED", "tentativa tardia") is False
    sessao_base.refresh_from_db()
    assert sessao_base.status == "COMPLETED"


@pytest.mark.django_db
def test_reabrir_para_retry_so_de_failed(sessao_base):
    assert reabrir_para_retry(sessao_base.id) is False
    finalizar_sessao(sessao_base.id, "FAILED", "erro de LLM")
    assert reabrir_para_retry(sessao_base.id) is True
    sessao_base.refresh_from_db()
    assert sessao_base.status == "RUNNING"
    assert sessao_base.finished_at is None
    # double-click: segunda reabertura não reprocessa
    finalizar_sessao(sessao_base.id, "FAILED", "de novo")
    assert reabrir_para_retry(sessao_base.id) is True
    assert reabrir_para_retry(sessao_base.id) is False


@pytest.mark.django_db
def test_encerrar_sessao_waiting_fica_terminal(sessao_base):
    sessao_base.status = "WAITING_FOR_APPROVAL"
    sessao_base.save(update_fields=["status"])
    ok = finalizar_sessao(sessao_base.id, "COMPLETED", "encerrada pelo usuário")
    sessao_base.refresh_from_db()
    assert ok is True
    assert sessao_base.status == "COMPLETED"
    assert sessao_base.finished_at is not None


@pytest.mark.django_db
def test_sweeper_expira_aprovacao_e_running_preso(db):
    tenant = Tenant.objects.create(name="Empresa Sweeper")
    dep = Department.objects.create(tenant=tenant, name="RH")
    user = User.objects.create_user(username="sweep", password="x")
    emp = Employee.objects.create(user=user, department=dep)
    template = AgentTemplate.objects.create(
        department=dep, name="Agente Sweep", life_status="PRONTO", created_by=emp
    )

    # TTL de aprovação é 72h (T126): envelhece além do prazo.
    antiga = timezone.now() - timedelta(hours=75)
    waiting = AgentSession.objects.create(
        agent_template=template, employee=emp, status="WAITING_FOR_APPROVAL"
    )
    AgentSession.objects.filter(pk=waiting.id).update(created_at=antiga)

    # TTL de RUNNING preso é 24h (o de aprovação é 2h): envelhece além do prazo.
    running = AgentSession.objects.create(agent_template=template, employee=emp, status="RUNNING")
    AgentSession.objects.filter(pk=running.id).update(
        created_at=timezone.now() - timedelta(hours=25)
    )

    fresca = AgentSession.objects.create(
        agent_template=template, employee=emp, status="WAITING_FOR_APPROVAL"
    )

    contagem = expirar_sessoes_presas()

    waiting.refresh_from_db()
    running.refresh_from_db()
    fresca.refresh_from_db()

    assert contagem["expiradas_aprovacao"] == 1
    assert contagem["presas_running"] == 1
    assert waiting.status == "FAILED"
    assert running.status == "FAILED"
    assert fresca.status == "WAITING_FOR_APPROVAL"
