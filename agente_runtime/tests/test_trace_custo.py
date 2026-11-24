# TRACE: 008-alta-coesao-baixo-acoplamento | Testes do trace e custo reais de cada chamada LLM (T146). | sha256:cec8cdbc
"""Testes do trace e custo reais de cada chamada LLM (T146).

Cobre a inferência de provedor, a persistência (`CustoRecurso`,
`AgentTraceEvent`, `SessionIO` e débito na sessão) e a chamada do
registrador pelo `AgenteNode`. Nenhum teste roda nesta etapa — validação
conjunta ao final.
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from langchain_core.messages import AIMessage, HumanMessage

from agente_runtime.grafo.modelo import provider_do_modelo
from agente_runtime.grafo.nodes.agente_node import AgenteNode
from agente_runtime.grafo.runtime_react import RuntimeReact
from agente_runtime.models import AgentSession, AgentTemplate, AgentTraceEvent, CustoRecurso
from auditoria.models import SessionIO
from multi_tenant.models import Department, Tenant


@pytest.fixture
def cenario(db, politica_liberada):
    tenant = Tenant.objects.create(name="PME Trace")
    politica_liberada(tenant)  # runtime fail-closed: sem política, LLM é bloqueado
    depto = Department.objects.create(tenant=tenant, name="TI")
    template = AgentTemplate.objects.create(
        department=depto, name="Agente Trace", life_status="ATIVO"
    )
    sessao = AgentSession.objects.create(agent_template=template, max_turns=3)
    return {"tenant": tenant, "depto": depto, "template": template, "sessao": sessao}


def _resposta() -> AIMessage:
    return AIMessage(
        content="resposta do modelo",
        usage_metadata={"input_tokens": 100, "output_tokens": 50, "total_tokens": 150},
        response_metadata={"model_name": "gpt-4o", "provider": "openai"},
    )


class TestProviderDoModelo:
    """Inferência de provedor quando o response_metadata não traz `provider`."""

    def test_classe_anthropic(self):
        modelo = type("ChatAnthropic", (), {})()
        assert provider_do_modelo(modelo) == "anthropic"

    def test_classe_bedrock_e_azure(self):
        assert provider_do_modelo(type("ChatBedrock", (), {})()) == "bedrock"
        assert provider_do_modelo(type("AzureChatOpenAI", (), {})()) == "azure"

    def test_base_url_revela_provedor_openai_compatible(self):
        modelo = type("ChatOpenAI", (), {"openai_api_base": "https://api.deepseek.com/v1"})()
        assert provider_do_modelo(modelo) == "deepseek"

    def test_chat_openai_sem_base_url_e_openai(self):
        modelo = type("ChatOpenAI", (), {"openai_api_base": None})()
        assert provider_do_modelo(modelo) == "openai"

    def test_classe_desconhecida_retorna_unknown(self):
        assert provider_do_modelo(type("QualquerCoisa", (), {})()) == "unknown"

    def test_runnable_binding_e_desembrulhado(self):
        interno = type("ChatAnthropic", (), {})()
        binding = type("RunnableBinding", (), {"bound": interno})()
        assert provider_do_modelo(binding) == "anthropic"


class TestRegistrarChamada:
    """`registrar_chamada_llm` alimenta trace, custo, IO e débito da sessão."""

    def test_persiste_trace_custo_io_e_debito(self, cenario):
        sessao = cenario["sessao"]
        estado = {
            "session_id": str(sessao.id),
            "tenant_id": str(cenario["tenant"].id),
            "department_id": str(cenario["depto"].id),
            "current_turn": 2,
        }

        RuntimeReact().registrar_chamada_llm(
            estado=estado,
            resposta=_resposta(),
            duracao_ms=350,
            provider="openai",
            modelo="gpt-4o",
            custo=0.0123,
            usage={"prompt_tokens": 100, "completion_tokens": 50},
        )

        evento = AgentTraceEvent.objects.get(session=sessao, tipo="llm")
        assert evento.turn == 2
        assert evento.custo == Decimal("0.0123")
        assert evento.detalhe["duracao_ms"] == 350
        assert evento.detalhe["total_tokens"] == 150

        custo = CustoRecurso.objects.get(session=sessao, recurso="llm")
        assert custo.provedor == "openai"
        assert custo.modelo == "gpt-4o"
        assert custo.quantidade == 150
        assert custo.custo == Decimal("0.0123")
        assert custo.tenant_id == cenario["tenant"].id

        sessao.refresh_from_db()
        assert float(sessao.accumulated_cost) == pytest.approx(0.0123)

        io = SessionIO.objects.get(session=sessao, turno=2, papel="intermediate")
        assert io.metadata["duracao_ms"] == 350
        assert io.metadata["tokens_input"] == 100

    def test_sessao_inexistente_nao_faz_nada(self, cenario, db):
        import uuid

        estado = {
            "session_id": str(uuid.uuid4()),
            "tenant_id": str(cenario["tenant"].id),
            "department_id": str(cenario["depto"].id),
            "current_turn": 1,
        }

        RuntimeReact().registrar_chamada_llm(
            estado=estado,
            resposta=_resposta(),
            duracao_ms=10,
            provider="openai",
            modelo="gpt-4o",
            custo=0.001,
            usage={"prompt_tokens": 10, "completion_tokens": 5},
        )

        assert not CustoRecurso.objects.exists()
        assert not AgentTraceEvent.objects.exists()


class _ModeloOk:
    def invoke(self, mensagens):
        return _resposta()


class _RuntimeCapturador:
    """Modelo fake + registrador que captura os kwargs (sem LLM real)."""

    def __init__(self, registrar_erro: Exception | None = None):
        self.registrar_erro = registrar_erro
        self.capturas: list[dict] = []

    def model_builder(self, tenant_id, *, tools=None, agent_template_id=None):
        return _ModeloOk()

    def registrar_chamada_llm(self, **kwargs):
        if self.registrar_erro:
            raise self.registrar_erro
        self.capturas.append(kwargs)


class _RuntimeSemRegistrar(_RuntimeCapturador):
    """Compat: runtime antigo sem `registrar_chamada_llm`."""

    registrar_chamada_llm = None


class TestAgenteNodeRegistra:
    """O node persiste a chamada real e nunca falha por causa da auditoria."""

    def _estado(self, cenario):
        return {
            "session_id": str(cenario["sessao"].id),
            "tenant_id": str(cenario["tenant"].id),
            "department_id": str(cenario["depto"].id),
            "agent_template_id": str(cenario["template"].id),
            "current_turn": 1,
            "accumulated_cost": 0.0,
            "status": "RUNNING",
            "messages": [HumanMessage(content="ola")],
            "live_status": {"phase": "idle", "steps": []},
            # Política liberada (fail-closed do AgenteNode): sem provedores
            # permitidos o node falha antes de chegar ao registrador.
            "politica_ia": {
                "provedores_permitidos": ["openai"],
                "categorias_tools_permitidas": ["leitura"],
            },
        }

    def test_node_chama_registrador_com_dados_reais(self, cenario):
        import weakref

        stub = _RuntimeCapturador()
        node = AgenteNode(tools=[], runtime_ref=weakref.ref(stub))

        resultado = node(self._estado(cenario))

        assert resultado["status"] == "RUNNING"
        assert resultado["accumulated_cost"] > 0
        assert len(stub.capturas) == 1
        registro = stub.capturas[0]
        assert registro["provider"] == "openai"
        assert registro["modelo"] == "gpt-4o"
        assert registro["custo"] > 0
        assert registro["usage"]["prompt_tokens"] == 100

    def test_falha_do_registrador_nao_derruba_o_node(self, cenario):
        import weakref

        stub = _RuntimeCapturador(registrar_erro=RuntimeError("banco indisponivel"))
        node = AgenteNode(tools=[], runtime_ref=weakref.ref(stub))

        resultado = node(self._estado(cenario))

        assert resultado["status"] == "RUNNING"
        assert resultado["messages"]

    def test_runtime_sem_registrador_continua_funcionando(self, cenario):
        import weakref

        stub = _RuntimeSemRegistrar()
        node = AgenteNode(tools=[], runtime_ref=weakref.ref(stub))

        resultado = node(self._estado(cenario))

        assert resultado["status"] == "RUNNING"
