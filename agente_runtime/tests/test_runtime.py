# TRACE: 008-alta-coesao-baixo-acoplamento | Testes do runtime: HITL por interrupt, retomada e medição de custo. | sha256:69ba5244
"""Testes do runtime: HITL por interrupt, retomada e medição de custo."""

import pytest
from django.contrib.auth.models import User

from agente_runtime.grafo.runtime import RuntimeDoAgente
from agente_runtime.models import AgentSession, AgentTemplate, AgentTraceEvent, CustoRecurso
from interface_no_code.models import ApprovalRequest
from multi_tenant.models import Department, Employee, Tenant

MARCAR_APROVACAO = "SOLICITAR_APROVACAO"
MARCAR_FINAL = "RESPOSTA_FINAL"


class RoteadorFake:
    """Roteador que devolve respostas roteirizadas sem chamar LLM real."""

    def __init__(self, conteudos):
        self.conteudos = list(conteudos)
        self.indice = 0

    def chamar(self, tenant_id, messages, max_tokens=4096, hyperparameters=None):
        texto = self.conteudos[min(self.indice, len(self.conteudos) - 1)]
        self.indice += 1
        return {
            "content": texto,
            "usage": {"prompt_tokens": 10, "completion_tokens": 5},
        }

    def resolver_provedor(self, tenant_id):
        return ("openai", None)

    def plan_model(self, provider, config):
        return "gpt-4o-mini"


@pytest.fixture
def base_fixture(db):
    tenant = Tenant.objects.create(name="Empresa Teste")
    dep = Department.objects.create(tenant=tenant, name="Financeiro")
    user = User.objects.create_user(username="analista", password="x")
    emp = Employee.objects.create(user=user, department=dep)
    template = AgentTemplate.objects.create(
        department=dep,
        name="Analista de Dados",
        life_status="PRONTO",
        created_by=emp,
    )
    return tenant, dep, emp, template


@pytest.mark.django_db
def test_fluxo_hitl_aprova_e_conclui(base_fixture):
    """Sessão deve congelar em aprovação e concluir após a decisão humana."""
    tenant, dep, emp, template = base_fixture
    sessao = AgentSession.objects.create(agent_template=template, employee=emp, max_turns=15)

    runtime = RuntimeDoAgente(
        roteador=RoteadorFake(
            [
                f"Preciso exportar. {MARCAR_APROVACAO}",
                "Exportacao concluida. RESPOSTA_FINAL",
            ]
        )
    )

    estado = runtime.rodar(sessao, "Exporte a planilha")

    sessao.refresh_from_db()
    assert sessao.status == "WAITING_FOR_APPROVAL"

    pedido = ApprovalRequest.objects.get(session=sessao, status="PENDING")
    assert pedido.proposed_payload["mensagem"].startswith("Preciso exportar")

    _estado = runtime.retomar(sessao, {"aprovado": True})

    sessao.refresh_from_db()
    assert sessao.status == "COMPLETED"
    assert sessao.finished_at is not None
    pedido.refresh_from_db()
    assert pedido.status == "APPROVED"

    assert AgentTraceEvent.objects.filter(session=sessao, tipo="llm").count() == 2, (
        "cada chamada de LLM deve gerar evento de rastreio"
    )
    assert AgentTraceEvent.objects.filter(session=sessao, tipo="aprovacao").count() == 1, (
        "a decisão de aprovação deve gerar evento"
    )


@pytest.mark.django_db
def test_fluxo_hitl_rejeita_e_conclui(base_fixture):
    """Rejeição deve encerrar a sessão sem executar a ação mutável."""
    tenant, dep, emp, template = base_fixture
    sessao = AgentSession.objects.create(agent_template=template, employee=emp, max_turns=15)

    runtime = RuntimeDoAgente(roteador=RoteadorFake([f"Quero deletar. {MARCAR_APROVACAO}"]))

    runtime.rodar(sessao, "Delete o registro")

    sessao.refresh_from_db()
    assert sessao.status == "WAITING_FOR_APPROVAL"

    estado = runtime.retomar(sessao, {"aprovado": False, "motivo": "Não autorizado"})

    sessao.refresh_from_db()
    assert sessao.status == "COMPLETED"
    assert estado.get("aprovacao") == {"aprovado": False, "motivo": "Não autorizado"}

    pedido = ApprovalRequest.objects.get(session=sessao)
    assert pedido.status == "REJECTED"
    assert pedido.rejection_feedback == "Não autorizado"


@pytest.mark.django_db
def test_custo_llm_medido_e_acumulado(base_fixture):
    """Cada chamada de LLM deve gerar CustoRecurso e acumular na sessão."""
    tenant, dep, emp, template = base_fixture
    sessao = AgentSession.objects.create(agent_template=template, employee=emp, max_turns=15)

    runtime = RuntimeDoAgente(roteador=RoteadorFake([f"Resposta. {MARCAR_FINAL}"]))

    runtime.rodar(sessao, "Pergunta simples")

    sessao.refresh_from_db()
    assert sessao.status == "COMPLETED"

    custos = CustoRecurso.objects.filter(session=sessao, recurso="llm")
    assert custos.count() == 1
    assert custos[0].tenant_id == tenant.id
    assert custos[0].unidade == "tokens"
    assert custos[0].quantidade == 15
    assert sessao.accumulated_cost > 0


@pytest.mark.django_db
def test_replay_estado_persistido(base_fixture):
    """O estado do grafo deve ser persistido para replay e auditoria."""
    tenant, dep, emp, template = base_fixture
    sessao = AgentSession.objects.create(agent_template=template, employee=emp, max_turns=15)

    runtime = RuntimeDoAgente(roteador=RoteadorFake([f"Resposta. {MARCAR_FINAL}"]))

    runtime.rodar(sessao, "Pergunta")

    sessao.refresh_from_db()
    assert sessao.state_data
    assert sessao.state_data["status"] == "COMPLETED"
    assert sessao.state_data["messages"][-1]["role"] == "assistant"
