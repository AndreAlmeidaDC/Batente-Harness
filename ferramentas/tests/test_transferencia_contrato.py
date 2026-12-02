# TRACE: 008-alta-coesao-baixo-acoplamento | Testes do contrato da delegação multiagente via ToolBus (T150). | sha256:61b97e55
"""Testes do contrato da delegação multiagente via ToolBus (T150).

Cobertura:
- Caminho real do ToolBus (``ctx`` → ids) com preservação do ``content``
- Compatibilidade da chave legada ``resposta``
- Isolamento de employee e sessão pai por tenant
- Falha do roteador preserva ``erro`` no estado da sub-sessão

Nenhum teste roda nesta etapa — validação conjunta ao final.
"""

from __future__ import annotations

from unittest.mock import patch

import pytest
from django.contrib.auth.models import User

from agente_runtime.models import AgentSession, AgentTemplate
from multi_tenant.models import Department, Employee, Tenant


@pytest.fixture
def cenario(db):
    tenant = Tenant.objects.create(name="PME Multi")
    depto = Department.objects.create(tenant=tenant, name="Operações")
    user = User.objects.create_user(username="op_multi", password="x12345678")
    employee = Employee.objects.create(user=user, department=depto)
    agente_origem = AgentTemplate.objects.create(
        name="Agente Origem T150", department=depto, gates_config={}
    )
    agente_destino = AgentTemplate.objects.create(
        name="Agente Destino T150", department=depto, gates_config={}
    )
    return {
        "tenant": tenant,
        "depto": depto,
        "employee": employee,
        "origem": agente_origem,
        "destino": agente_destino,
    }


def _ctx(cenario, **extras) -> dict:
    ctx = {
        "tenant_id": str(cenario["tenant"].id),
        "department_id": str(cenario["depto"].id),
        "employee_id": str(cenario["employee"].id),
        "session_id": None,
    }
    ctx.update(extras)
    return ctx


def _registrar():
    from ferramentas.transferencia import _registrar_no_toolbus

    _registrar_no_toolbus()


class TestCaminhoRealToolBus:
    """O wrapper do ToolBus entrega ids do ctx e preserva o content."""

    def test_invoke_preserva_content(self, cenario):
        from ferramentas.toolbus import ToolBus

        _registrar()
        with patch("billing_byok.services.roteador.RoteadorLLM") as mock_roteador:
            mock_roteador.return_value.chamar.return_value = {
                "content": "Resposta do destino",
                "usage": {},
            }
            bus = ToolBus(_ctx(cenario))
            tools = {t.name: t for t in bus.tools_langchain(["transferencia"])}
            assert "transferencia" in tools
            resultado = tools["transferencia"].invoke(
                {
                    "destino": "Agente Destino T150",
                    "mensagem": "Fare uma pesquisa",
                    "contexto": {"tema": "IA"},
                }
            )
        assert resultado["status"] == "ok"
        assert resultado["resultado"] == "Resposta do destino"
        assert resultado["agente"] == "Agente Destino T150"

    def test_sem_ctx_retorna_erro_nao_typeerror(self, cenario):
        from ferramentas.toolbus import obter_ferramenta

        _registrar()
        spec = obter_ferramenta("transferencia")
        resultado = spec.funcao(
            destino="Agente Destino T150",
            mensagem="Olá",
            contexto={},
        )
        assert resultado["status"] == "erro"
        assert "erro" in resultado

    def test_chave_legada_resposta_compativel(self, cenario):
        from ferramentas.toolbus import obter_ferramenta

        _registrar()
        spec = obter_ferramenta("transferencia")
        with patch("billing_byok.services.roteador.RoteadorLLM") as mock_roteador:
            mock_roteador.return_value.chamar.return_value = {"resposta": "legado"}
            resultado = spec.funcao(
                destino="Agente Destino T150",
                mensagem="Olá",
                contexto={},
                ctx=_ctx(cenario),
            )
        assert resultado["status"] == "ok"
        assert resultado["resultado"] == "legado"


class TestIsolamentoPorTenant:
    """Employee e sessão pai são escopados pelo tenant do contexto."""

    def test_employee_de_outro_tenant(self, cenario):
        from ferramentas.toolbus import obter_ferramenta

        tenant2 = Tenant.objects.create(name="PME Outro")
        depto2 = Department.objects.create(tenant=tenant2, name="Outro")
        user2 = User.objects.create_user(username="outro_op", password="x12345678")
        employee2 = Employee.objects.create(user=user2, department=depto2)
        _registrar()
        spec = obter_ferramenta("transferencia")
        resultado = spec.funcao(
            destino="Agente Destino T150",
            mensagem="Olá",
            contexto={},
            ctx=_ctx(cenario, employee_id=str(employee2.id)),
        )
        assert resultado["status"] == "erro"
        assert "Employee" in resultado["erro"]

    def test_sessao_pai_de_outro_tenant(self, cenario):
        from ferramentas.toolbus import obter_ferramenta

        tenant2 = Tenant.objects.create(name="PME Pai Outro")
        depto2 = Department.objects.create(tenant=tenant2, name="Pai Outro")
        template2 = AgentTemplate.objects.create(
            name="Template Pai Outro", department=depto2, gates_config={}
        )
        sessao_t2 = AgentSession.objects.create(agent_template=template2, max_turns=3)
        _registrar()
        spec = obter_ferramenta("transferencia")
        resultado = spec.funcao(
            destino="Agente Destino T150",
            mensagem="Olá",
            contexto={},
            ctx=_ctx(cenario, session_id=str(sessao_t2.id)),
        )
        assert resultado["status"] == "erro"
        assert "pai" in resultado["erro"]


class TestEstadoDaSubSessao:
    """Sub-sessão guarda o resultado e o erro sem perder estado."""

    def test_resultado_gravado_na_sub_sessao(self, cenario):
        from ferramentas.toolbus import obter_ferramenta

        _registrar()
        spec = obter_ferramenta("transferencia")
        with patch("billing_byok.services.roteador.RoteadorLLM") as mock_roteador:
            mock_roteador.return_value.chamar.return_value = {"content": "ok-embed"}
            resultado = spec.funcao(
                destino="Agente Destino T150",
                mensagem="Olá",
                contexto={},
                ctx=_ctx(cenario),
            )
        sub = AgentSession.objects.get(pk=resultado["sub_sessao_id"])
        assert sub.status == "COMPLETED"
        assert sub.state_data["resultado"] == "ok-embed"
        assert sub.state_data["mensagem_inicial"] == "Olá"

    def test_falha_do_roteador_preserva_erro(self, cenario):
        from ferramentas.toolbus import obter_ferramenta

        _registrar()
        spec = obter_ferramenta("transferencia")
        with patch("billing_byok.services.roteador.RoteadorLLM") as mock_roteador:
            mock_roteador.return_value.chamar.side_effect = RuntimeError("sem chave")
            resultado = spec.funcao(
                destino="Agente Destino T150",
                mensagem="Olá",
                contexto={},
                ctx=_ctx(cenario),
            )
        assert resultado["status"] == "erro"
        sub = AgentSession.objects.get(pk=resultado["sub_sessao_id"])
        assert sub.status == "FAILED"
        assert "sem chave" in sub.state_data["erro"]
