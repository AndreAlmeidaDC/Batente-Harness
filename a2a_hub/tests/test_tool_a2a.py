# TRACE: 008-alta-coesao-baixo-acoplamento | Testes da tool ''a2a_delegar'' (integração A2A -> runtime). | sha256:1d8ed912
"""Testes da tool ``a2a_delegar`` (integração A2A -> runtime).

Cobrem registro no ToolBus, allowlist, isolamento por tenant, resolução do
Agent Card (ID/nome/ambiguidade/inativo) e o contrato de retorno da
delegação. O bridge é mockado: a política e o HTTP têm testes próprios em
``test_politica_a2a.py`` e ``test_contrato_delegacao.py``.
"""

from __future__ import annotations

from unittest.mock import patch

import pytest
from django.contrib.auth.models import User

from a2a_hub.models import A2aAgentCard
from ferramentas.toolbus import HARNESS_TOOLS, ToolBus, obter_ferramenta
from multi_tenant.models import Department, Employee, Tenant


@pytest.fixture
def ambiente(db):
    tenant = Tenant.objects.create(name="Tenant Tool A2A", active_plan_status="ACTIVE")
    depto = Department.objects.create(tenant=tenant, name="Operacoes")
    user = User.objects.create_user(username="tool_a2a", password="x")
    employee = Employee.objects.create(user=user, department=depto)
    return tenant, depto, employee


def _ctx(tenant, depto, employee=None, allowlist=("a2a_delegar",)):
    return {
        "tenant_id": str(tenant.id),
        "department_id": str(depto.id),
        "employee_id": str(employee.id) if employee else "",
        "tool_allowlist": list(allowlist),
    }


def _card(tenant, depto, nome="Agente Credito", **extra):
    dados = {
        "tenant": tenant,
        "department": depto,
        "nome": nome,
        "card_type": "local",
        "endpoint_url": "http://localhost:9999/a2a",
    }
    dados.update(extra)
    return A2aAgentCard.objects.create(**dados)


def _executar(ctx, **kwargs):
    argumentos = {"agente": "Agente Credito", "mensagem": "consulte o limite"}
    argumentos.update(kwargs)
    return ToolBus(ctx).executar(obter_ferramenta("a2a_delegar"), argumentos)


class TestRegistro:
    def test_registrada_como_fonte_externa_de_risco_medio(self):
        spec = obter_ferramenta("a2a_delegar")
        assert spec.categoria == "a2a"
        assert spec.risco == "medio"
        assert spec.requer_aprovacao is False

    def test_nao_e_harness_tool(self):
        """Delegar para agente externo e capacidade opcional: exige allowlist."""
        assert "a2a_delegar" not in HARNESS_TOOLS


class TestExecucao:
    def test_delega_e_devolve_contrato_compacto(self, ambiente):
        tenant, depto, employee = ambiente
        card = _card(tenant, depto)
        resposta = {
            "resultado": {
                "task_id": "task-1",
                "status": "TASK_STATE_COMPLETED",
                "content": "limite de 5 mil",
            },
            "duracao_ms": 12,
        }
        with patch("a2a_hub.services.bridge.delegar_tarefa", return_value=resposta) as delegar:
            resultado = _executar(_ctx(tenant, depto, employee))

        assert resultado == {
            "agente": "Agente Credito",
            "task_id": "task-1",
            "status": "TASK_STATE_COMPLETED",
            "resposta": "limite de 5 mil",
            "duracao_ms": 12,
        }
        args, kwargs = delegar.call_args
        assert args[0].id == card.id
        assert args[1] == "consulte o limite"
        assert kwargs["employee"].id == employee.id
        assert kwargs["timeout_s"] is None

    def test_fora_da_allowlist_nao_executa(self, ambiente):
        tenant, depto, employee = ambiente
        _card(tenant, depto)
        with patch("a2a_hub.services.bridge.delegar_tarefa") as delegar:
            resultado = _executar(_ctx(tenant, depto, employee, allowlist=[]))
        assert "fora da allowlist" in resultado["erro"]
        delegar.assert_not_called()

    def test_sem_tenant_bloqueia(self, ambiente):
        tenant, depto, employee = ambiente
        _card(tenant, depto)
        ctx = _ctx(tenant, depto, employee)
        ctx["tenant_id"] = None
        with patch("a2a_hub.services.bridge.delegar_tarefa") as delegar:
            resultado = _executar(ctx)
        assert "sem tenant" in resultado["erro"]
        delegar.assert_not_called()

    def test_resolve_pelo_id(self, ambiente):
        tenant, depto, employee = ambiente
        card = _card(tenant, depto)
        with patch(
            "a2a_hub.services.bridge.delegar_tarefa",
            return_value={"resultado": {"task_id": "t", "status": "OK"}, "duracao_ms": 1},
        ) as delegar:
            resultado = _executar(_ctx(tenant, depto, employee), agente=str(card.id))
        assert resultado["task_id"] == "t"
        assert delegar.call_args[0][0].id == card.id

    def test_timeout_e_repassado(self, ambiente):
        tenant, depto, employee = ambiente
        _card(tenant, depto)
        with patch(
            "a2a_hub.services.bridge.delegar_tarefa",
            return_value={"resultado": {"task_id": "t", "status": "OK"}, "duracao_ms": 1},
        ) as delegar:
            _executar(_ctx(tenant, depto, employee), timeout_s=7)
        assert delegar.call_args.kwargs["timeout_s"] == 7

    def test_card_de_outro_tenant_nao_e_alcancavel(self, ambiente):
        tenant, depto, employee = ambiente
        outro = Tenant.objects.create(name="Outro Tenant A2A")
        outro_depto = Department.objects.create(tenant=outro, name="Financeiro")
        _card(outro, outro_depto, nome="Agente Alheio")

        with patch("a2a_hub.services.bridge.delegar_tarefa") as delegar:
            resultado = _executar(_ctx(tenant, depto, employee), agente="Agente Alheio")

        assert "não encontrado" in resultado["erro"]
        delegar.assert_not_called()

    def test_card_inativo_nao_e_alcancavel(self, ambiente):
        tenant, depto, employee = ambiente
        _card(tenant, depto, is_active=False)
        with patch("a2a_hub.services.bridge.delegar_tarefa") as delegar:
            resultado = _executar(_ctx(tenant, depto, employee))
        assert "não encontrado" in resultado["erro"]
        delegar.assert_not_called()

    def test_nome_ambiguo_lista_candidatos(self, ambiente):
        tenant, depto, employee = ambiente
        _card(tenant, depto, nome="Agente Fiscal A")
        _card(tenant, depto, nome="Agente Fiscal B")
        with patch("a2a_hub.services.bridge.delegar_tarefa") as delegar:
            resultado = _executar(_ctx(tenant, depto, employee), agente="Fiscal")
        assert "ambíguo" in resultado["erro"]
        assert "Agente Fiscal A" in resultado["erro"]
        assert "Agente Fiscal B" in resultado["erro"]
        delegar.assert_not_called()

    def test_erro_do_bridge_preserva_task_e_status(self, ambiente):
        tenant, depto, employee = ambiente
        _card(tenant, depto)
        resposta = {
            "erro": "task remota TASK_STATE_FAILED",
            "resultado": {
                "task_id": "task-9",
                "status": "TASK_STATE_FAILED",
                "content": "falhou",
            },
            "duracao_ms": 9,
        }
        with patch("a2a_hub.services.bridge.delegar_tarefa", return_value=resposta):
            resultado = _executar(_ctx(tenant, depto, employee))
        assert resultado["erro"] == "task remota TASK_STATE_FAILED"
        assert resultado["task_id"] == "task-9"
        assert resultado["status"] == "TASK_STATE_FAILED"
        assert resultado["duracao_ms"] == 9


class TestResolucaoDoCard:
    """Otimizacao OPP-20261202: resolver exato+parcial em UMA consulta."""

    def test_nome_parcial_usa_uma_query(self, ambiente, django_assert_num_queries):
        from ferramentas.tools_a2a import _resolver_card

        tenant, depto, _employee = ambiente
        _card(tenant, depto, nome="Agente Credito")

        with django_assert_num_queries(1):
            card, motivo = _resolver_card("Credito", tenant.id)

        assert motivo == ""
        assert card.nome == "Agente Credito"

    def test_exato_tem_prioridade_sobre_parcial(self, ambiente):
        from ferramentas.tools_a2a import _resolver_card

        tenant, depto, _employee = ambiente
        _card(tenant, depto, nome="Credito")
        _card(tenant, depto, nome="Agente Credito Especial")

        card, motivo = _resolver_card("Credito", tenant.id)

        assert motivo == ""
        assert card.nome == "Credito"


class TestBind:
    def test_montar_tools_vincula_so_com_allowlist(self, ambiente):
        """A ponte chega ao runtime pelo bind, respeitando a allowlist (T131)."""
        from agente_runtime.ferramentas import montar_tools
        from agente_runtime.models import AgentTemplate

        tenant, depto, employee = ambiente
        agente = AgentTemplate.objects.create(
            department=depto,
            name="Agente A2A",
            tool_allowlist=["a2a_delegar"],
        )
        ctx = _ctx(tenant, depto, employee)

        nomes = {tool.name for tool in montar_tools(agente, ctx)}
        assert "a2a_delegar" in nomes

        agente.tool_allowlist = []
        nomes_sem = {tool.name for tool in montar_tools(agente, ctx)}
        assert "a2a_delegar" not in nomes_sem
