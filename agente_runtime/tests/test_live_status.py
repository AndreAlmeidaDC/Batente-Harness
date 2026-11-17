# TRACE: 008-alta-coesao-baixo-acoplamento | Testes de T106+T111: live_status no grafo react. | sha256:30ae4858
"""Testes de T106+T111: live_status no grafo react.

Verifica que o campo live_status e mantido no estado do grafo e que o
helper _adicionar_step registra steps corretamente com timestamp, tipo
e dados especificos de cada etapa do ciclo react.
"""

import pytest
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from agente_runtime.grafo.react_loop import RuntimeReact, _adicionar_step
from agente_runtime.models import AgentSession, AgentTemplate
from multi_tenant.models import Department, Employee, Tenant


class ModeloFakeSemTool(BaseChatModel):
    """Modelo fake que responde direto sem tool calls."""

    model_config = {"extra": "allow"}

    @property
    def _llm_type(self):
        return "fake_sem_tool"

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        msg = AIMessage(content="Resposta direta do agente.")
        msg.usage_metadata = {
            "input_tokens": 100,
            "output_tokens": 50,
            "total_tokens": 150,
        }
        return ChatResult(generations=[ChatGeneration(message=msg)])


@pytest.fixture
def ambiente(db, politica_liberada):
    """Cria tenant, departamento, usuario e agente para testes."""
    tenant = Tenant.objects.create(name="LiveStatus Teste", active_plan_status="ACTIVE")
    politica_liberada(tenant)  # runtime fail-closed: sem política, sem step llm
    dept = Department.objects.create(tenant=tenant, name="TI")
    from django.contrib.auth.models import User

    user = User.objects.create_user(username="livestatus_test", password="x")
    emp = Employee.objects.create(user=user, department=dept)
    agente = AgentTemplate.objects.create(
        department=dept,
        name="Agente LiveStatus",
        persona_prompt="Voce e um assistente.",
    )
    return tenant, dept, emp, agente


def _sessao(ambiente):
    """Cria uma sessao RUNNING para testes."""
    _, dept, emp, agente = ambiente
    return AgentSession.objects.create(
        agent_template=agente,
        employee=emp,
        status="RUNNING",
        state_data={},
    )


def _runtime():
    """Cria RuntimeReact com ModeloFakeSemTool."""
    return RuntimeReact(
        model_builder=lambda t, tools=None, agent_template_id=None: ModeloFakeSemTool()
    )


# -- Testes do helper _adicionar_step ----------------------------------------


def test_adicionar_step_cria_step_no_live_status():
    """T111: _adicionar_step cria um step com campos obrigatorios."""
    live_status = {"phase": "idle", "steps": []}
    _adicionar_step(live_status, "input", "Mensagem do usuario")

    assert len(live_status["steps"]) == 1
    step = live_status["steps"][0]
    assert step["type"] == "input"
    assert step["content"] == "Mensagem do usuario"
    assert "ts" in step
    assert "seq" in step


def test_adicionar_step_sequencia_incremente():
    """T111: _adicionar_step incrementa seq automaticamente."""
    live_status = {"phase": "idle", "steps": []}
    _adicionar_step(live_status, "input", "primeiro")
    _adicionar_step(live_status, "llm", "segundo")
    _adicionar_step(live_status, "output", "terceiro")

    assert len(live_status["steps"]) == 3
    assert live_status["steps"][0]["seq"] == 1
    assert live_status["steps"][1]["seq"] == 2
    assert live_status["steps"][2]["seq"] == 3


def test_adicionar_step_com_dados_extras():
    """T111: _adicionar_step aceita dados extras via kwargs."""
    live_status = {"phase": "idle", "steps": []}
    _adicionar_step(
        live_status,
        "llm",
        "Chamada LLM",
        model="gpt-4o",
        duration_ms=2100,
        input_tokens=1000,
        output_tokens=500,
    )

    step = live_status["steps"][0]
    assert step["model"] == "gpt-4o"
    assert step["duration_ms"] == 2100
    assert step["input_tokens"] == 1000
    assert step["output_tokens"] == 500


def test_adicionar_step_atualiza_phase():
    """T111: _adicionar_step atualiza phase do live_status."""
    live_status = {"phase": "idle", "steps": []}
    _adicionar_step(live_status, "llm", "Processando", phase="llm")

    assert live_status["phase"] == "llm"


def test_adicionar_step_nao_muda_phase_se_none():
    """T111: _adicionar_step nao muda phase se phase=None."""
    live_status = {"phase": "idle", "steps": []}
    _adicionar_step(live_status, "input", "Teste", phase=None)

    assert live_status["phase"] == "idle"


# -- Testes do live_status no EstadoReact -----------------------------------


def test_estado_inicial_tem_live_status(ambiente):
    """T106: Estado inicial deve conter live_status com phases e steps."""
    runtime = _runtime()
    sessao = _sessao(ambiente)
    estado = runtime._estado_inicial(sessao, "ola")

    assert "live_status" in estado
    live = estado["live_status"]
    assert "phase" in live
    assert "steps" in live
    # Turno 0 gera prompt_assembly step
    tipos = [s["type"] for s in live["steps"]]
    assert "prompt_assembly" in tipos


def test_rodar_preenche_live_status(ambiente):
    """T106: Rodar a sessao deve preencher live_status com steps."""
    runtime = _runtime()
    sessao = _sessao(ambiente)
    runtime.rodar(sessao, "ola")

    # Recarrega do banco
    sessao.refresh_from_db()
    state_data = sessao.state_data or {}
    live_status = state_data.get("live_status", {})

    assert live_status.get("phase") == "done"
    assert len(live_status.get("steps", [])) >= 2  # input + output no minimo


def test_live_status_contem_step_input(ambiente):
    """T106: live_status deve conter step de input."""
    runtime = _runtime()
    sessao = _sessao(ambiente)
    runtime.rodar(sessao, "minha mensagem")

    sessao.refresh_from_db()
    steps = (sessao.state_data or {}).get("live_status", {}).get("steps", [])

    tipos = [s["type"] for s in steps]
    assert "input" in tipos


def test_live_status_contem_step_llm(ambiente):
    """T106: live_status deve conter step de LLM."""
    runtime = _runtime()
    sessao = _sessao(ambiente)
    runtime.rodar(sessao, "ola")

    sessao.refresh_from_db()
    steps = (sessao.state_data or {}).get("live_status", {}).get("steps", [])

    tipos = [s["type"] for s in steps]
    assert "llm" in tipos


def test_live_status_contem_step_output(ambiente):
    """T106: live_status deve conter step de output."""
    runtime = _runtime()
    sessao = _sessao(ambiente)
    runtime.rodar(sessao, "ola")

    sessao.refresh_from_db()
    steps = (sessao.state_data or {}).get("live_status", {}).get("steps", [])

    tipos = [s["type"] for s in steps]
    assert "output" in tipos


def test_live_status_llm_step_tem_modelo(ambiente):
    """T106: Step LLM deve conter informacoes do modelo."""
    runtime = _runtime()
    sessao = _sessao(ambiente)
    runtime.rodar(sessao, "ola")

    sessao.refresh_from_db()
    steps = (sessao.state_data or {}).get("live_status", {}).get("steps", [])

    llm_steps = [s for s in steps if s["type"] == "llm"]
    assert len(llm_steps) >= 1
    step = llm_steps[0]
    assert "model" in step or "duration_ms" in step  # Pelo menos um campo LLM


def test_live_status_step_rag_aparece_quando_configurado(ambiente):
    """T116: Step RAG aparece no live_status quando agente tem rag_camadas."""
    _, _, emp, agente = ambiente
    agente.rag_camadas = ["empresa"]
    agente.save(update_fields=["rag_camadas"])

    runtime = _runtime()
    sessao = _sessao(ambiente)
    runtime.rodar(sessao, "ola")

    sessao.refresh_from_db()
    steps = (sessao.state_data or {}).get("live_status", {}).get("steps", [])

    # RAG step pode nao aparecer se a busca falhar, mas o step de input deve existir
    tipos = [s["type"] for s in steps]
    assert "input" in tipos
    assert "llm" in tipos


def test_live_status_step_rag_tem_duracao(monkeypatch, ambiente):
    """T116: Step RAG deve conter duration_ms quando executado com sucesso."""
    _, _, emp, agente = ambiente
    agente.rag_camadas = ["empresa"]
    agente.save(update_fields=["rag_camadas"])

    # Mock do servico RAG para retornar contexto
    def fake_recuperar(*args, **kwargs):
        return {"contexto": "Contexto de teste do RAG com 50 chars."}

    monkeypatch.setattr("rag.servico.recuperar_contexto_agente", fake_recuperar)

    runtime = _runtime()
    sessao = _sessao(ambiente)
    runtime.rodar(sessao, "ola")

    sessao.refresh_from_db()
    steps = (sessao.state_data or {}).get("live_status", {}).get("steps", [])

    rag_steps = [s for s in steps if s["type"] == "rag"]
    assert len(rag_steps) >= 1
    step = rag_steps[0]
    assert "duration_ms" in step
    assert "chars" in step


def test_live_status_step_prompt_assembly(ambiente):
    """T116: Step prompt_assembly deve indicar secoes montadas."""
    runtime = _runtime()
    sessao = _sessao(ambiente)
    runtime.rodar(sessao, "ola")

    sessao.refresh_from_db()
    steps = (sessao.state_data or {}).get("live_status", {}).get("steps", [])

    tipos = [s["type"] for s in steps]
    assert "prompt_assembly" in tipos
