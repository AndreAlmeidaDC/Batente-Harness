# TRACE: 008-alta-coesao-baixo-acoplamento | Testes da T132: decisão do broker obrigatória antes da execução. | sha256:d7cf1b1e
"""Testes da T132: decisão do broker obrigatória antes da execução.

Cobre: contrato explícito gate→apos_gate (``not_required``), verificação
fail-closed da decisão no banco (``_verificar_decisao_broker``) e o bloqueio
por tool no ``FerramentaNode`` (``_autorizada_por_broker``) — INV-05/INV-06.
"""

import pytest
from django.contrib.auth.models import User
from langchain_core.messages import AIMessage
from langgraph.graph import END

from agente_runtime.grafo.nodes.apos_gate_node import AposGateNode
from agente_runtime.grafo.nodes.ferramenta_node import FerramentaNode
from agente_runtime.grafo.nodes.gate_node import GateNode
from agente_runtime.grafo.react_loop_helpers import (
    _autorizada_por_broker,
    _verificar_decisao_broker,
)
from multi_tenant.models import (
    Department,
    ExecutionRequest,
    MachineInstance,
    ResourceScope,
    Tenant,
)

_SESSAO_FALSA = "11111111-2222-3333-4444-555555555555"


@pytest.fixture
def criar_pedido(db):
    """Factory de ``ExecutionRequest`` com todos os FKs obrigatórios."""
    tenant = Tenant.objects.create(name="Broker T132", active_plan_status="ACTIVE")
    dept = Department.objects.create(tenant=tenant, name="Financeiro")
    user = User.objects.create_user(username="broker_t132", password="x")
    machine = MachineInstance.objects.create(
        tenant=tenant, user=user, instance_key="broker-t132", name="PC T132"
    )
    scope = ResourceScope.objects.create(
        tenant=tenant,
        name="Escopo T132",
        scope_type="local",
        resource_id="t132-scope",
        path="/srv/t132",
        allowed_departments=["Financeiro"],
        allowed_actions=["comm_skill"],
        allow_read=True,
        allow_write=True,
    )

    def criar(status="approved", action="comm_skill"):
        return ExecutionRequest.objects.create(
            tenant=tenant,
            user=user,
            department=dept,
            machine=machine,
            resource_scope=scope,
            action=action,
            status=status,
        )

    return criar


def _estado_com_tool(nome, aprovacao, args=None):
    return {
        "messages": [
            AIMessage(
                content="",
                tool_calls=[{"name": nome, "args": args or {}, "id": "c1", "type": "tool_call"}],
            )
        ],
        "session_id": _SESSAO_FALSA,
        "aprovacao": aprovacao,
        "live_status": {"phase": "idle", "steps": []},
        # Política liberada (fail-closed do runtime): sem ela o guardrail da
        # política bloqueia antes do broker e o teste não exercita o INV-06.
        "politica_ia": {
            "provedores_permitidos": ["openai"],
            "categorias_tools_permitidas": ["leitura", "escrita"],
            "tools_proibidas": [],
        },
    }


# -- contrato gate -> apos_gate ----------------------------------------------


def test_gate_sem_mutaveis_devolve_decisao_explicita():
    """T132: sem ferramentas mutáveis o gate decide ``not_required`` (não None)."""
    node = GateNode([], None)
    estado = {
        "messages": [
            AIMessage(
                content="",
                tool_calls=[
                    {"name": "data_hora_atual", "args": {}, "id": "c1", "type": "tool_call"}
                ],
            )
        ]
    }
    saida = node(estado)
    assert saida["aprovacao"] == {"status": "not_required", "aprovado": True, "executar": True}


def test_apos_gate_sem_decisao_fail_closed():
    """Estado corrompido (sem decisão do gate) nunca chega à ferramenta."""
    node = AposGateNode([], None)
    assert node({}) == END
    assert node({"aprovacao": None}) == END
    assert node({"aprovacao": {"status": "denied", "aprovado": True}}) == END
    assert node({"aprovacao": {"aprovado": True, "executar": False}}) == END
    assert node({"aprovacao": {"aprovado": False}}) == END
    # decisões explícitas que autorizam a execução
    assert (
        node({"aprovacao": {"status": "not_required", "aprovado": True, "executar": True}})
        == "ferramenta"
    )
    assert (
        node({"aprovacao": {"aprovado": True, "executar": True, "status": "approved"}})
        == "ferramenta"
    )


# -- verificação da decisão no banco -----------------------------------------


def test_verificar_decisao_broker_sem_ids_bloqueia():
    assert "sem pedido" in _verificar_decisao_broker([])


def test_verificar_decisao_broker_aprovado_passa(criar_pedido):
    pedido = criar_pedido(status="approved")
    assert _verificar_decisao_broker([str(pedido.id)]) == ""


def test_verificar_decisao_broker_pendente_bloqueia(criar_pedido):
    pedido = criar_pedido(status="pending_policy")
    motivo = _verificar_decisao_broker([str(pedido.id)])
    assert "não aprovada" in motivo
    assert "pending_policy" in motivo


def test_verificar_decisao_broker_negado_bloqueia(criar_pedido):
    pedido = criar_pedido(status="denied")
    assert "denied" in _verificar_decisao_broker([str(pedido.id)])


@pytest.mark.django_db
def test_verificar_decisao_broker_id_inexistente_bloqueia():
    motivo = _verificar_decisao_broker(["00000000-0000-0000-0000-000000000000"])
    assert "não encontrado" in motivo


# -- autorização por tool antes de invocar -----------------------------------


def test_autorizada_nao_mutavel_passa_sem_broker():
    ok, motivo = _autorizada_por_broker({}, "data_hora_atual")
    assert ok is True
    assert motivo == ""


def test_autorizada_mutavel_sem_estado_de_aprovacao_bloqueia():
    ok, motivo = _autorizada_por_broker({"aprovacao": None}, "comm_skill")
    assert ok is False
    assert motivo


def test_ferramenta_node_bloqueia_mutavel_sem_decisao_broker():
    node = FerramentaNode([], None)
    estado = _estado_com_tool(
        "comm_skill", {"status": "not_required", "aprovado": True, "executar": True}
    )
    saida = node(estado)
    conteudo = saida["messages"][0].content
    assert conteudo.startswith("Execução bloqueada")
    assert "sem pedido de política" in conteudo


def test_ferramenta_node_bloqueia_payload_aprovado_mas_banco_pendente(criar_pedido):
    """INV-06: payload aprovado sem decisão registrada não executa."""
    pedido = criar_pedido(status="pending_policy")
    node = FerramentaNode([], None)
    estado = _estado_com_tool(
        "comm_skill",
        {
            "aprovado": True,
            "executar": True,
            "status": "approved",
            "execution_request_ids": [str(pedido.id)],
        },
    )
    saida = node(estado)
    conteudo = saida["messages"][0].content
    assert conteudo.startswith("Execução bloqueada")
    assert "pending_policy" in conteudo


def test_ferramenta_node_bloqueia_banco_negado(criar_pedido):
    pedido = criar_pedido(status="denied")
    node = FerramentaNode([], None)
    estado = _estado_com_tool(
        "comm_skill",
        {
            "aprovado": True,
            "executar": True,
            "status": "approved",
            "execution_request_ids": [str(pedido.id)],
        },
    )
    saida = node(estado)
    assert "denied" in saida["messages"][0].content


def test_ferramenta_node_nao_mutavel_nao_exige_broker():
    node = FerramentaNode([], None)
    estado = _estado_com_tool(
        "data_hora_atual", {"status": "not_required", "aprovado": True, "executar": True}
    )
    saida = node(estado)
    # sem bind real a tool não existe, mas NÃO é bloqueada pelo broker.
    # O conteúdo chega ao LLM com o status explícito (política de erro) e a
    # contagem de tentativas.
    assert saida["messages"][0].content == (
        "[resultado da ferramenta: ERRO] (falha 1/3)\nFerramenta não encontrada: data_hora_atual"
    )
