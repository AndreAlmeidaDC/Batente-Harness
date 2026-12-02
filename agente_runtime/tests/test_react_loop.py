# TRACE: 008-alta-coesao-baixo-acoplamento | Testes do react_loop real: ToolNode, allowlist, gates e auditoria. | sha256:36743e97
"""Testes do react_loop real: ToolNode, allowlist, gates e auditoria.

Usa um chat model LangChain fake que alterna entre emitir tool_calls e
responder final, permitindo testar o ciclo completo sem chave de API.
"""

import pytest
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from agente_runtime.grafo.react_loop import RuntimeReact
from agente_runtime.models import AgentSession, AgentTemplate, AgentTraceEvent
from ferramentas.models import ToolCallLog
from multi_tenant.models import (
    Department,
    Employee,
    ExecutionRequest,
    GovernanceLevel,
    ResourceScope,
    Tenant,
)


class ModeloFake(BaseChatModel):
    """Modelo fake que escolhe tool baseada na intenção do usuário e responde após ToolMessage."""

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

    def _escolher_tool(self, mensagem_usuario: str):
        """Escolhe tool baseada em palavras-chave na mensagem do usuário."""
        if not self.tools:
            return None

        mensagem_lower = mensagem_usuario.lower().strip()

        # Saudações simples - não usa tools
        if mensagem_lower in ["oi", "olá", "ola", "hey", "hi", "hello", "tudo bem", "tudo bem?"]:
            return None

        # Palavras-chave para comm_skill
        if any(
            palavra in mensagem_lower
            for palavra in ["envie", "comunicado", "envio", "mande", "notifique", "avise"]
        ):
            for tool in self.tools:
                if tool.name == "comm_skill":
                    return tool

        # Palavras-chave para analise_sql
        if any(
            palavra in mensagem_lower
            for palavra in [
                "total",
                "quantos",
                "quantas",
                "lista",
                "busque",
                "query",
                "sql",
                "banco",
                "dados",
            ]
        ):
            for tool in self.tools:
                if tool.name == "analise_sql":
                    return tool

        # Palavras-chave para file_skill_office
        if any(
            palavra in mensagem_lower for palavra in ["crie", "arquivo", "escreva", "salve", "gere"]
        ):
            for tool in self.tools:
                if tool.name == "file_skill_office":
                    return tool

        # Palavras-chave para web_skill
        if any(
            palavra in mensagem_lower
            for palavra in ["busque", "pesquise", "procure", "internet", "web"]
        ):
            for tool in self.tools:
                if tool.name == "web_skill":
                    return tool

        # Fallback: primeira tool disponível (para compatibilidade)
        return self.tools[0]

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        self.chamadas += 1
        sequencia = getattr(self, "_sequencia", None)
        if sequencia is not None:
            return ChatResult(
                generations=[ChatGeneration(message=AIMessage(**sequencia[self.chamadas - 1]))]
            )
        ultima = messages[-1] if messages else None
        if ultima is not None and getattr(ultima, "type", "") == "tool":
            return ChatResult(
                generations=[ChatGeneration(message=AIMessage(content="Concluído com sucesso!"))]
            )

        # Extrai mensagem do usuário
        mensagem_usuario = ""
        for msg in reversed(messages):
            if getattr(msg, "type", "") == "human":
                mensagem_usuario = getattr(msg, "content", "")
                break

        tool = self._escolher_tool(mensagem_usuario)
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
def ambiente(db, politica_liberada):
    tenant = Tenant.objects.create(name="React Teste", active_plan_status="ACTIVE")
    politica_liberada(tenant)  # runtime fail-closed: sem política, LLM/tools bloqueados
    dept = Department.objects.create(tenant=tenant, name="Financeiro")
    from django.contrib.auth.models import User

    governance = GovernanceLevel.objects.create(
        tenant=tenant, name="Gerente React", pode_executar_rotinas=True
    )
    user = User.objects.create_user(username="react", password="x")
    emp = Employee.objects.create(user=user, department=dept, governance_level=governance)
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
    return RuntimeReact(
        model_builder=lambda tenant, tools=None, agent_template_id=None: ModeloFake(tools=tools)
    )


def test_react_loop_executa_tool_e_audita(ambiente):
    runtime = _runtime()
    sessao = _sessao(ambiente, ["analise_sql"])
    runtime.rodar(sessao, "qual o total?")
    sessao.refresh_from_db()
    assert sessao.status == "COMPLETED"
    assert sessao.current_turn >= 2
    assert ToolCallLog.objects.filter(session=sessao, tool_name="analise_sql").exists()
    assert AgentTraceEvent.objects.filter(session=sessao, tipo="tool").exists()


def test_react_loop_gate_aprovacao_interrompe_e_retoma(ambiente):
    runtime = _runtime()
    sessao = _sessao(ambiente, ["comm_skill"])
    runtime.rodar(sessao, "envie comunicado")
    sessao.refresh_from_db()
    assert sessao.status == "WAITING_FOR_APPROVAL"
    assert ToolCallLog.objects.filter(session=sessao).count() == 0

    # T132: a retomada exige decisão registrada no broker (pedido vinculado)
    pedido = (
        ExecutionRequest.objects.filter(session=sessao, action="comm_skill")
        .order_by("-created_at")
        .first()
    )
    assert pedido is not None
    runtime.retomar(
        sessao,
        {"aprovado": True, "motivo": "", "execution_request_id": str(pedido.id)},
    )
    sessao.refresh_from_db()
    assert sessao.status == "COMPLETED"
    assert ToolCallLog.objects.filter(session=sessao, tool_name="comm_skill").exists()


def test_react_loop_gate_rejeitado_nao_executa_tool(ambiente):
    runtime = _runtime()
    sessao = _sessao(ambiente, ["comm_skill"])
    runtime.rodar(sessao, "envie comunicado")
    pedido = (
        ExecutionRequest.objects.filter(session=sessao, action="comm_skill")
        .order_by("-created_at")
        .first()
    )
    assert pedido is not None
    runtime.retomar(
        sessao,
        {
            "aprovado": False,
            "motivo": "não autorizado",
            "execution_request_id": str(pedido.id),
        },
    )
    sessao.refresh_from_db()
    pedido.refresh_from_db()
    assert pedido.status == "denied"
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
    sessao.refresh_from_db()

    pending = (
        ExecutionRequest.objects.filter(
            tenant=tenant,
            department=dept,
            user=emp.user,
            action="comm_skill",
        )
        .order_by("-created_at")
        .first()
    )

    assert pending is not None
    assert pending.status == "pending_policy"
    assert pending.approval_required is True

    runtime.retomar(
        sessao, {"aprovado": True, "motivo": "Autorizado", "execution_request_id": str(pending.id)}
    )
    pending.refresh_from_db()
    # T132: decisão registrada no broker antes da execução (payload não basta)
    assert pending.status == "approved"
    assert ToolCallLog.objects.filter(session=sessao, tool_name="comm_skill").exists()


def test_react_loop_sem_tools_responde_direto(ambiente):
    runtime = _runtime()
    sessao = _sessao(ambiente, ["ferramenta_inexistente"])
    runtime.rodar(sessao, "oi")
    sessao.refresh_from_db()
    assert sessao.status == "COMPLETED"
    assert ToolCallLog.objects.filter(session=sessao).count() == 0


def test_react_loop_max_turns_com_tool_call_pendente_fecha_sessao(ambiente):
    """T127: max_turns estourado com tool_calls termina COMPLETED, sem RUNNING órfã."""
    runtime = _runtime()
    sessao = _sessao(ambiente, ["comm_skill"])
    sessao.max_turns = 1
    sessao.save(update_fields=["max_turns"])

    runtime.rodar(sessao, "envie comunicado")
    sessao.refresh_from_db()

    assert sessao.status == "COMPLETED"
    assert sessao.finished_at is not None
    assert sessao.state_data.get("status") == "COMPLETED"
    assert sessao.state_data.get("terminal_motivo")

    messages = sessao.state_data.get("messages") or []
    ultima = messages[-1]
    assert not ultima.get("tool_calls")
    assert ultima.get("content")
    assert ToolCallLog.objects.filter(session=sessao).count() == 0


def test_fechar_tool_calls_pendentes_rede_seguranca_t127():
    """T127: fallback limpa AIMessage com tool_calls órfãs e grava motivo."""
    from agente_runtime.grafo.react_loop_helpers import _fechar_tool_calls_pendentes

    resultado = {
        "status": "RUNNING",
        "current_turn": 3,
        "messages": [
            AIMessage(content="olá"),
            AIMessage(
                content="",
                tool_calls=[
                    {"name": "comm_skill", "args": {}, "id": "call_x", "type": "tool_call"}
                ],
            ),
        ],
    }
    _fechar_tool_calls_pendentes(resultado, max_turns=3)
    ultima = resultado["messages"][-1]
    assert not getattr(ultima, "tool_calls", None)
    assert "Limite total de 3 turnos" in ultima.content
    assert "limite de 3 turnos" in resultado["terminal_motivo"]


def test_fechar_tool_calls_pendentes_nao_toca_conversa_normal_t127():
    """T127: rede de segurança é no-op quando a última mensagem é final normal."""
    from agente_runtime.grafo.react_loop_helpers import _fechar_tool_calls_pendentes

    tool_call = {
        "name": "comm_skill",
        "args": {},
        "id": "call_y",
        "type": "tool_call",
    }
    historico = [
        AIMessage(content="oi"),
        AIMessage(content="", tool_calls=[tool_call]),
        ToolMessage(content="ok", tool_call_id="call_y"),
        AIMessage(content="Concluído com sucesso!"),
    ]
    resultado = {"status": "RUNNING", "messages": historico}
    _fechar_tool_calls_pendentes(resultado, max_turns=15)

    assert resultado["messages"][1].tool_calls
    assert resultado["messages"][-1].content == "Concluído com sucesso!"
    assert "terminal_motivo" not in resultado
