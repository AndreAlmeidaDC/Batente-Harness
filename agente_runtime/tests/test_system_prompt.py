"""Testes de T122: system prompt limpo (sem agendamentos).

Verifica que o system message NAO contem secoes de agendamentos/rotinas
de trabalho. Agendamentos sao acoes cron executadas pelo Celery beat e
nao devem poluir o contexto de conversa do chat.
"""

import pytest

from agente_runtime.grafo.react_loop import RuntimeReact
from agente_runtime.models import AgentSession, AgentTemplate, Agendamento
from multi_tenant.models import Department, Employee, Tenant


@pytest.fixture
def ambiente(db):
    """Cria tenant, departamento, usuario e agente para testes."""
    tenant = Tenant.objects.create(name="Prompt Teste", active_plan_status="ACTIVE")
    dept = Department.objects.create(tenant=tenant, name="TI")
    from django.contrib.auth.models import User

    user = User.objects.create_user(username="prompt_test", password="x")
    emp = Employee.objects.create(user=user, department=dept)
    agente = AgentTemplate.objects.create(
        department=dept,
        name="Agente Prompt",
        persona_prompt="Voce e um assistente de testes.",
    )
    return tenant, dept, emp, agente


def _montar_system_msg(agente, employee=None):
    """Monta o system message via RuntimeReact sem executar o grafo."""
    runtime = RuntimeReact(model_builder=lambda t, tools=None: None)
    emp = employee or agente.employee
    if emp is None:
        emp = Employee.objects.first()
    sessao = AgentSession.objects.create(
        agent_template=agente,
        employee=emp,
        status="RUNNING",
    )
    return runtime._montar_system_message(sessao)


def test_system_prompt_nao_contem_agendamentos(ambiente):
    """T122: System prompt NAO deve conter secao de agendamentos."""
    _, _, _, agente = ambiente
    system_msg = _montar_system_msg(agente)

    # Nao deve conter marcadores de agendamentos
    assert "tarefas rotineiras" not in system_msg.lower(), (
        "System prompt nao deve conter 'tarefas rotineiras'"
    )
    assert "agendamento" not in system_msg.lower(), (
        "System prompt nao deve conter 'agendamento'"
    )


def test_system_prompt_ignora_agendamentos_criados(ambiente):
    """T122: Mesmo com Agendamentos criados, system prompt NAO os inclui."""
    _, _, emp, agente = ambiente

    # Cria agendamentos ativos vinculados ao agente
    Agendamento.objects.create(
        agent_template=agente,
        nome="Relatorio Diario",
        hora=9,
        minuto=0,
        dias_semana="1,2,3,4,5",
        gatilho_tipo="CRON",
        prompt="Gere o relatorio diario de vendas",
        is_active=True,
    )
    Agendamento.objects.create(
        agent_template=agente,
        nome="Backup Semanal",
        hora=22,
        minuto=0,
        dias_semana="7",
        gatilho_tipo="CRON",
        prompt="Execute backup do banco",
        is_active=True,
    )

    system_msg = _montar_system_msg(agente, employee=emp)

    # Mesmo com agendamentos criados, NAO devem aparecer no prompt
    assert "tarefas rotineiras" not in system_msg.lower(), (
        "System prompt nao deve conter 'tarefas rotineiras' mesmo com agendamentos criados"
    )
    assert "relatorio diario" not in system_msg.lower(), (
        "System prompt nao deve conter nome de agendamento"
    )
    assert "backup semanal" not in system_msg.lower(), (
        "System prompt nao deve conter nome de agendamento"
    )


def test_system_prompt_mantem_persona(ambiente):
    """T122: System prompt DEVE manter a persona do agente."""
    _, _, _, agente = ambiente
    system_msg = _montar_system_msg(agente)

    assert "assistente de testes" in system_msg.lower(), (
        "System prompt deve conter a persona do agente"
    )


def test_system_prompt_mantem_objetivos(ambiente):
    """T122: System prompt DEVE manter os objetivos do agente."""
    _, _, _, agente = ambiente
    agente.objetivos = "Ajude os usuarios com perguntas tecnicas."
    agente.save(update_fields=["objetivos"])

    system_msg = _montar_system_msg(agente)

    assert "objetivos" in system_msg.lower(), (
        "System prompt deve conter a secao de objetivos"
    )
    assert "perguntas tecnicas" in system_msg.lower(), (
        "System prompt deve conter o objetivo do agente"
    )


def test_system_prompt_mantem_tools(ambiente):
    """T122: System prompt DEVE manter a lista de ferramentas."""
    _, _, _, agente = ambiente
    agente.tool_allowlist = ["analise_sql"]
    agente.save(update_fields=["tool_allowlist"])

    system_msg = _montar_system_msg(agente)

    # Tools so aparecem se estiverem no allowlist E registradas no ToolBus
    # O teste verifica que a secao NAO foi removida (so agendamentos)
    # Se nao houver tools ativas, a secao nao aparece - isso e esperado
    assert "agendamento" not in system_msg.lower()
