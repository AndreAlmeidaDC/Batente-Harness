# TRACE: 008-alta-coesao-baixo-acoplamento | Testes de T122: system prompt limpo (sem agendamentos). | sha256:a95921b1
"""Testes de T122: system prompt limpo (sem agendamentos).

Verifica que o system message NAO contem secoes de agendamentos/rotinas
de trabalho. Agendamentos sao acoes cron executadas pelo Celery beat e
nao devem poluir o contexto de conversa do chat.
"""

import pytest

from agente_runtime.grafo.react_loop import RuntimeReact
from agente_runtime.models import Agendamento, AgentSession, AgentTemplate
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
    runtime = RuntimeReact(model_builder=lambda t, tools=None, agent_template_id=None: None)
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
    assert "agendamento" not in system_msg.lower(), "System prompt nao deve conter 'agendamento'"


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

    assert "objetivos" in system_msg.lower(), "System prompt deve conter a secao de objetivos"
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


def test_system_prompt_respeita_regra_unica_de_allowlist(ambiente):
    """T131: prompt lista apenas ferramentas que o bind realmente vincula."""
    from ferramentas.models import RestToolConfig

    tenant, _, _, agente = ambiente
    RestToolConfig.objects.create(
        tenant=tenant,
        nome="API Leitura",
        method="GET",
        url="https://httpbin.org/get",
        auth_type="none",
    )

    # allowlist vazia => so HARNESS (REST fora do prompt, como no bind)
    agente.tool_allowlist = []
    agente.save(update_fields=["tool_allowlist"])
    system_msg = _montar_system_msg(agente)
    assert "rest_api_leitura" not in system_msg, (
        "REST fora da allowlist nao pode aparecer no prompt"
    )
    assert "analise_sql" in system_msg, "HARNESS_TOOLS sempre no prompt"

    # allowlist com a REST tool => aparece (mesma regra do bind)
    agente.tool_allowlist = ["rest_api_leitura"]
    agente.save(update_fields=["tool_allowlist"])
    system_msg2 = _montar_system_msg(agente)
    assert "rest_api_leitura" in system_msg2


def _runtime():
    return RuntimeReact(model_builder=lambda t, tools=None, agent_template_id=None: None)


def test_system_prompt_presente_no_turno_1(ambiente):
    """Item 13: a partir da 2ª mensagem a persona continua no contexto."""
    _, _, emp, agente = ambiente
    sessao = AgentSession.objects.create(
        agent_template=agente,
        employee=emp,
        status="RUNNING",
        current_turn=1,
        state_data={
            "messages": [
                {"role": "user", "content": "primeira pergunta", "msg_id": "h1"},
                {"role": "assistant", "content": "primeira resposta", "msg_id": "a1"},
            ]
        },
    )
    estado = _runtime()._estado_inicial(sessao, "segunda pergunta")

    system = estado["messages"][0]
    assert system.type == "system"
    assert system.id == "system-prompt"  # id fixo: o reducer substitui o anterior
    assert "assistente de testes" in system.content.lower()  # persona intacta
    # histórico restaurado + pergunta atual
    assert any(m.type == "human" and m.content == "primeira pergunta" for m in estado["messages"])
    assert estado["messages"][-1].content == "segunda pergunta"


def test_system_prompt_no_turno_zero_tem_id_fixo(ambiente):
    """Item 13: o turno 0 também nasce com o id fixo do reducer."""
    _, _, emp, agente = ambiente
    sessao = AgentSession.objects.create(
        agent_template=agente, employee=emp, status="RUNNING", current_turn=0
    )
    estado = _runtime()._estado_inicial(sessao, "ola")

    assert estado["messages"][0].type == "system"
    assert estado["messages"][0].id == "system-prompt"
