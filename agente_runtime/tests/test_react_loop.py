"""Testes do react_loop real: ToolNode, allowlist, gates e auditoria.

Usa um chat model LangChain fake que alterna entre emitir tool_calls e
responder final, permitindo testar o ciclo completo sem chave de API.
"""

import pytest
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from agente_runtime.grafo.react_loop import RuntimeReact
from agente_runtime.models import AgentSession, AgentTemplate, AgentTraceEvent
from ferramentas.models import ToolCallLog
from multi_tenant.models import Department, Employee, ExecutionRequest, ResourceScope, Tenant


class ModeloFake(BaseChatModel):
    """Modelo fake que chama a primeira tool e responde após a ToolMessage."""

    model_config = {"extra": "allow"}

    def __init__(self, tools=None, **kwargs):
        super().__init__(**kwargs)
        self.tools = tools or []
        self._sequencia = None
        self.chamadas = 0

    @property
    def _llm_type(self):
        return "fake"

    def bind_tools(self, tools, **kwargs):
        self.tools = tools
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        self.chamadas += 1
        sequencia = getattr(self, "_sequencia", None)
        if sequencia is not None:
            return ChatResult(generations=[ChatGeneration(message=AIMessage(**sequencia[self.chamadas - 1]))])
        ultima = messages[-1] if messages else None
        if ultima is not None and getattr(ultima, "type", "") == "tool":
            return ChatResult(
                generations=[ChatGeneration(message=AIMessage(content="Concluído com sucesso!"))]
            )
        tool = self.tools[0] if self.tools else None
        if tool is None:
            return ChatResult(
                generations=[ChatGeneration(message=AIMessage(content="Resposta sem ferramentas."))]
            )
        args = (
            {
                "destinatarios": ["financeiro@empresa.com"],
                "assunto": "Comunicado",
                "corpo": "Texto de teste",
            }
            if tool.name == "comm_skill"
            else {"consulta": "SELECT 1"}
        )
        return ChatResult(
            generations=[
                ChatGeneration(
                    message=AIMessage(
                        content="",
                        tool_calls=[
                            {
                                "name": tool.name,
                                "args": args,
                                "id": "call_1",
                                "type": "tool_call",
                            }
                        ],
                    )
                )
            ]
        )


@pytest.fixture
def ambiente(db):
    tenant = Tenant.objects.create(name="React Teste", active_plan_status="ACTIVE")
    dept = Department.objects.create(tenant=tenant, name="Financeiro")
    from django.contrib.auth.models import User

    user = User.objects.create_user(username="react", password="x")
    emp = Employee.objects.create(user=user, department=dept)
    return tenant, dept, emp


def _sessao(ambiente, allowlist):
    _, dept, emp = ambiente
    agente = AgentTemplate.objects.create(
        department=dept,
        name="Agente React",
        tool_allowlist=allowlist,
    )
    return AgentSession.objects.create(agent_template=agente, employee=emp, status="RUNNING")


def _runtime():
    return RuntimeReact(model_builder=lambda tenant, tools=None: ModeloFake(tools=tools))


def test_react_loop_executa_tool_e_audita(ambiente):
    runtime = _runtime()
    sessao = _sessao(ambiente, ["analise_sql"])
    estado = runtime.rodar(sessao, "qual o total?")
    assert sessao.status == "COMPLETED"
    assert sessao.current_turn >= 2
    assert ToolCallLog.objects.filter(session=sessao, tool_name="analise_sql").exists()
    assert AgentTraceEvent.objects.filter(session=sessao, tipo="tool").exists()


def test_react_loop_gate_aprovacao_interrompe_e_retoma(ambiente):
    runtime = _runtime()
    sessao = _sessao(ambiente, ["comm_skill"])
    estado = runtime.rodar(sessao, "envie comunicado")
    assert sessao.status == "WAITING_FOR_APPROVAL"
    assert ToolCallLog.objects.filter(session=sessao).count() == 0

    estado = runtime.retomar(sessao, {"aprovado": True, "motivo": ""})
    assert sessao.status == "COMPLETED"
    assert ToolCallLog.objects.filter(session=sessao, tool_name="comm_skill").exists()


def test_react_loop_gate_rejeitado_nao_executa_tool(ambiente):
    runtime = _runtime()
    sessao = _sessao(ambiente, ["comm_skill"])
    runtime.rodar(sessao, "envie comunicado")
    runtime.retomar(sessao, {"aprovado": False, "motivo": "não autorizado"})
    assert sessao.status == "COMPLETED"
    assert ToolCallLog.objects.filter(session=sessao, tool_name="comm_skill").count() == 0


def test_react_loop_cria_execucao_tenant_ao_entrar_em_gate(ambiente):
    runtime = _runtime()
    sessao = _sessao(ambiente, ["comm_skill"])
    tenant, dept, emp = ambiente
    ResourceScope.objects.get_or_create(
        tenant=tenant,
        resource_id="builtin-comm-skill",
        defaults={
            "name": "Comunicados internos",
            "scope_type": "local",
            "path": "/srv/empresa/comunicados",
            "allowed_departments": [dept.name],
            "allowed_actions": ["comm_skill", "write", "read"],
            "allow_read": True,
            "allow_write": True,
        },
    )

    runtime.rodar(sessao, "envie comunicado")

    pending = ExecutionRequest.objects.filter(
        tenant=tenant,
        department=dept,
        user=emp.user,
        action="comm_skill",
    ).order_by("-created_at").first()

    assert pending is not None
    assert pending.status == "pending_policy"
    assert pending.approval_required is True

    runtime.retomar(sessao, {"aprovado": True, "motivo": "Autorizado", "execution_request_id": str(pending.id)})
    pending.refresh_from_db()
    assert pending.status == "approved"
    assert ToolCallLog.objects.filter(session=sessao, tool_name="comm_skill").exists()


def test_react_loop_sem_tools_responde_direto(ambiente):
    runtime = _runtime()
    sessao = _sessao(ambiente, ["ferramenta_inexistente"])
    estado = runtime.rodar(sessao, "oi")
    assert sessao.status == "COMPLETED"
    assert ToolCallLog.objects.filter(session=sessao).count() == 0