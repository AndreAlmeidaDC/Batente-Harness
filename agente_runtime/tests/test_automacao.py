# TRACE: 008-alta-coesao-baixo-acoplamento | Testes dos modos de execução (T043) e tarefas rotineiras (T044). | sha256:25f8712f
"""Testes dos modos de execução (T043) e tarefas rotineiras (T044).

Não depende de fixtures globais; monta o tenant/departamento/agente no teste.
"""

import pytest
from django.utils import timezone

from agente_runtime.agendamento import (
    agendamento_casa,
    calcular_proxima_execucao,
    criar_sessao_sistema,
    executar_agendamentos_devidos,
    executar_agendamentos_por_gatilho,
    validar_crontab,
)
from agente_runtime.grafo.registry import BlueprintDesconhecido, registry
from agente_runtime.models import Agendamento, AgendamentoExecucao, AgentTemplate

pytestmark = pytest.mark.django_db


def _base():
    from multi_tenant.models import Department, Employee, Tenant, User

    tenant = Tenant.objects.create(name="Tenant Automação")
    user = User.objects.create_user(username="dono_auto", password="x12345678")
    depto = Department.objects.create(name="Vendas", tenant=tenant)
    employee = Employee.objects.create(user=user, department=depto)
    return tenant, depto, employee


def _agente():
    tenant, depto, employee = _base()
    template = AgentTemplate.objects.create(
        name="Agente Rotina",
        department=depto,
        employee=employee,
        spec_json={},
        life_status="ATIVO",
        gates_config={"max_turns": 3},
    )
    return template


def _tarefa(template, **campos):
    padrao = {
        "agent_template": template,
        "nome": "Tarefa de teste",
        "gatilho_tipo": "CRON",
        "dias_semana": "1,2,3,4,5",
        "hora": 9,
        "minuto": 0,
        "prompt": "Rode a tarefa.",
        "is_active": True,
    }
    padrao.update(campos)
    return Agendamento.objects.create(**padrao)


def test_registry_registra_react_loop():
    assert "react_loop" in registry.listar()
    runtime = registry.construir(_agente())
    from agente_runtime.grafo.react_loop import RuntimeReact

    assert isinstance(runtime, RuntimeReact)


def test_registry_blueprint_desconhecido():
    with pytest.raises(BlueprintDesconhecido):
        registry.obter("blueprint_inexistente")


def test_sessao_sistema_sem_funcionario():
    template = _agente()
    sessao = criar_sessao_sistema(template, "Gere o relatório diário.")
    assert sessao.employee is None
    assert sessao.agent_template == template
    assert sessao.status == "RUNNING"


def test_validar_crontab():
    assert validar_crontab("0 9 * * 1-5")
    assert not validar_crontab("0 9 * * 1-5 extra")


def test_agendamento_casa_por_dia_e_horario():
    from datetime import datetime as _dt

    template = _agente()
    tarefa = _tarefa(template, dias_semana="1,2,3,4,5", hora=9, minuto=0)
    segunda = timezone.make_aware(_dt(2026, 8, 24, 9, 0))
    domingo = timezone.make_aware(_dt(2026, 8, 23, 9, 0))
    assert agendamento_casa(tarefa, segunda)
    assert not agendamento_casa(tarefa, segunda.replace(hour=10))
    assert not agendamento_casa(tarefa, domingo)


def test_agendamento_nao_cron_nao_casa():
    template = _agente()
    tarefa = _tarefa(template, gatilho_tipo="MANUAL")
    assert not agendamento_casa(tarefa, timezone.now())


def test_calcular_proxima_execucao():
    from datetime import timedelta

    template = _agente()
    tarefa = _tarefa(template, dias_semana="1,2,3,4,5", hora=9, minuto=0)
    desde = timezone.localtime(timezone.now()).replace(hour=10, minute=59, second=0, microsecond=0)
    while desde.isoweekday() > 5:
        desde += timedelta(days=1)
    proxima = calcular_proxima_execucao(tarefa, desde=desde)
    assert proxima is not None
    assert proxima.hour == 9
    assert proxima.minute == 0
    assert proxima.isoweekday() <= 5


def test_calcular_proxima_execucao_manual_retorna_none():
    template = _agente()
    tarefa = _tarefa(template, gatilho_tipo="MANUAL")
    assert calcular_proxima_execucao(tarefa) is None


def test_executar_agendamentos_devidos_executa_e_historiciza():
    template = _agente()
    agora = timezone.now()
    tarefa = _tarefa(
        template,
        nome="Rotina de teste",
        dias_semana=str(agora.isoweekday()),
        hora=agora.hour,
        minuto=agora.minute,
    )
    executadas = executar_agendamentos_devidos(agora=agora)
    assert len(executadas) == 1
    execucao = executadas[0]
    assert execucao.session is not None
    assert execucao.session.employee is None
    assert execucao.status in ("COMPLETED", "FAILED")
    tarefa.refresh_from_db()
    assert tarefa.last_run_at == agora
    assert tarefa.next_run_at is not None
    assert AgendamentoExecucao.objects.filter(agendamento=tarefa).count() == 1


def test_agendamento_inativo_nao_executa():
    template = _agente()
    agora = timezone.now()
    _tarefa(template, nome="Rotina pausada", is_active=False)
    assert executar_agendamentos_devidos(agora=agora) == []


def test_agendamento_nao_devido_nao_executa():
    template = _agente()
    agora = timezone.now()
    _tarefa(
        template,
        nome="Rotina futura",
        dias_semana=str((agora.isoweekday() % 7) + 1),
        hora=(agora.hour + 3) % 24,
        minuto=agora.minute,
    )
    assert executar_agendamentos_devidos(agora=agora) == []


def test_gatilho_email_filtra_remetente():
    template = _agente()
    tarefa = _tarefa(
        template,
        nome="Triagem de e-mail",
        gatilho_tipo="EMAIL",
        gatilho_config={"remetente_contem": "@fornecedor.com", "assunto_contem": "Fatura"},
    )
    executadas = executar_agendamentos_por_gatilho(
        "EMAIL",
        config={"from": "notas@fornecedor.com", "subject": "Fatura 1234"},
    )
    assert len(executadas) == 1
    assert (
        executar_agendamentos_por_gatilho(
            "EMAIL",
            config={"from": "marketing@outra.com", "subject": "Promoção"},
        )
        == []
    )
    assert AgendamentoExecucao.objects.filter(agendamento=tarefa).count() == 1
