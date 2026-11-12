# TRACE: 008-alta-coesao-baixo-acoplamento | Testes do score de conformidade LGPD + PL 2338/2023. | sha256:a98ea6d0
"""Testes do score de conformidade LGPD + PL 2338/2023.

Cobre os 6 criterios do _calcular_score_conformidade, provando que:
- cenario vazio/recente e conforme ("nao se aplica" => 1.0)
- cenario com dados sensiveis vencidos derruba a anonimizacao
- sessao sem registro de decisao derruba a explicabilidade
- tool mutavel sem aprovacao derruba a supervisao
"""

import uuid
from datetime import timedelta

import pytest
from django.utils import timezone

from auditoria.views import _calcular_score_conformidade

from interface_no_code.test_gestao import criar_empresa, criar_usuario


def _agente(dept, **kwargs):
    from agente_runtime.models import AgentTemplate

    return AgentTemplate.objects.create(
        name=f"Ag-{uuid.uuid4().hex[:6]}", department=dept, **kwargs
    )


def _sessao(agente, emp, status="COMPLETED"):
    from agente_runtime.models import AgentSession

    return AgentSession.objects.create(
        agent_template=agente, employee=emp, status=status, state_data={}
    )


def _criterio(resultado, nome):
    return next(c for c in resultado["criterios"] if c["nome"] == nome)


@pytest.mark.django_db
def test_score_cenario_vazio_eh_conforme():
    """Tenant novo (sem dados) deve pontuar 100 — nada vencido, nada pendente."""
    tenant, dept = criar_empresa()
    criar_usuario("supervisor", dept, username="sup")

    r = _calcular_score_conformidade(tenant)
    assert r["score"] == 100.0
    assert r["classificacao"] == "CONFORME"


@pytest.mark.django_db
def test_anonimizacao_cai_com_dado_vencido_em_claro():
    """Trace com employee_id/prompt em claro e >90 dias derruba o criterio."""
    from agente_runtime.models import AgentTraceEvent

    tenant, dept = criar_empresa()
    emp_user = criar_usuario("supervisor", dept, username="sup")
    sessao = _sessao(_agente(dept), emp_user.employee)

    evt = AgentTraceEvent.objects.create(
        session=sessao,
        turn=1,
        tipo="llm",
        detalhe={"employee_id": str(emp_user.employee.id), "prompt": "cpf 123"},
        custo=0,
    )
    evt.created_at = timezone.now() - timedelta(days=100)
    evt.save(update_fields=["created_at"])

    r = _calcular_score_conformidade(tenant)
    assert _criterio(r, "LGPD - Anonimizacao")["valor"] == 0.0


@pytest.mark.django_db
def test_anonimizacao_ok_apos_anonymizar_logs():
    """Apos rodar a rotina, o criterio volta a 1.0."""
    from agente_runtime.models import AgentTraceEvent
    from observabilidade.compliance import anonymizar_logs

    tenant, dept = criar_empresa()
    emp_user = criar_usuario("supervisor", dept, username="sup")
    sessao = _sessao(_agente(dept), emp_user.employee)

    evt = AgentTraceEvent.objects.create(
        session=sessao,
        turn=1,
        tipo="llm",
        detalhe={"employee_id": str(emp_user.employee.id), "prompt": "cpf 123"},
        custo=0,
    )
    evt.created_at = timezone.now() - timedelta(days=100)
    evt.save(update_fields=["created_at"])

    anonymizar_logs(str(tenant.id), dias=90)

    r = _calcular_score_conformidade(tenant)
    assert _criterio(r, "LGPD - Anonimizacao")["valor"] == 1.0


@pytest.mark.django_db
def test_retencao_cai_com_registro_fora_do_prazo():
    """Trace mais antigo que 90 dias reduz a retencao proporcional."""
    from agente_runtime.models import AgentTraceEvent

    tenant, dept = criar_empresa()
    emp_user = criar_usuario("supervisor", dept, username="sup")
    sessao = _sessao(_agente(dept), emp_user.employee)

    AgentTraceEvent.objects.create(session=sessao, turn=1, tipo="llm", custo=0)
    antigo = AgentTraceEvent.objects.create(session=sessao, turn=2, tipo="llm", custo=0)
    antigo.created_at = timezone.now() - timedelta(days=120)
    antigo.save(update_fields=["created_at"])
    # anonimizar para isolar o criterio de retencao
    antigo.detalhe = {}
    antigo.save(update_fields=["detalhe"])

    r = _calcular_score_conformidade(tenant)
    assert _criterio(r, "LGPD - Retencao")["valor"] == 0.5


@pytest.mark.django_db
def test_risco_cai_sem_classificacao_e_sobe_apos_classificar(monkeypatch):
    """Agente sem nivel_risco derruba (sem auto-classify); classificar corrige."""
    from observabilidade.evals import classificar_risco_tenant

    tenant, dept = criar_empresa()
    criar_usuario("supervisor", dept, username="sup")
    _agente(dept)

    # Desliga o auto-classify embutido em _calcular_score_conformidade
    monkeypatch.setattr("auditoria.views.classificar_risco_tenant", lambda t: [])

    r = _calcular_score_conformidade(tenant)
    assert _criterio(r, "PL 2338 - Classificacao de risco")["valor"] == 0.0

    # Restaura o comportamento real e classifica
    monkeypatch.setattr("auditoria.views.classificar_risco_tenant", classificar_risco_tenant)
    classificar_risco_tenant(tenant)

    r = _calcular_score_conformidade(tenant)
    assert _criterio(r, "PL 2338 - Classificacao de risco")["valor"] == 1.0


@pytest.mark.django_db
def test_explicabilidade_cai_sem_sessionio_e_sobe_com():
    """Sessao sem registro de decisao derruba; com intermediate sobe."""
    from auditoria.models import SessionIO

    tenant, dept = criar_empresa()
    emp_user = criar_usuario("supervisor", dept, username="sup")
    sessao = _sessao(_agente(dept), emp_user.employee)

    r = _calcular_score_conformidade(tenant)
    assert _criterio(r, "PL 2338 - Explicabilidade")["valor"] == 0.0

    SessionIO.objects.create(
        session=sessao, turno=0, papel="intermediate", conteudo="decisao registrada"
    )

    r = _calcular_score_conformidade(tenant)
    assert _criterio(r, "PL 2338 - Explicabilidade")["valor"] == 1.0


@pytest.mark.django_db
def test_supervisao_cai_com_tool_mutavel_sem_gate(monkeypatch):
    """Chamada de tool mutavel sem ApprovalRequest derruba a supervisao."""
    from ferramentas.models import ToolCallLog

    tenant, dept = criar_empresa()
    emp_user = criar_usuario("supervisor", dept, username="sup")
    sessao = _sessao(_agente(dept), emp_user.employee)

    ToolCallLog.objects.create(session=sessao, tool_name="tool_mutavel_xyz")

    # Simula o ToolBus dizendo que a tool e mutavel
    monkeypatch.setattr("auditoria.views._tool_requer_aprovacao", lambda nome: True)

    r = _calcular_score_conformidade(tenant)
    assert _criterio(r, "PL 2338 - Supervisao humana")["valor"] == 0.0


@pytest.mark.django_db
def test_supervisao_sobe_com_gate(monkeypatch):
    """Tool mutavel coberta por ApprovalRequest sobe a supervisao."""
    from ferramentas.models import ToolCallLog
    from interface_no_code.models import ApprovalRequest

    tenant, dept = criar_empresa()
    emp_user = criar_usuario("supervisor", dept, username="sup")
    sessao = _sessao(_agente(dept), emp_user.employee, status="WAITING_FOR_APPROVAL")

    ToolCallLog.objects.create(session=sessao, tool_name="tool_mutavel_xyz")
    ApprovalRequest.objects.create(
        session=sessao,
        employee=emp_user.employee,
        action_description="Executar acao mutavel",
        status="APPROVED",
    )

    monkeypatch.setattr("auditoria.views._tool_requer_aprovacao", lambda nome: True)

    r = _calcular_score_conformidade(tenant)
    assert _criterio(r, "PL 2338 - Supervisao humana")["valor"] == 1.0


@pytest.mark.django_db
def test_verificacao_cai_sem_resultado_e_sobe_com_pass():
    """Agente com verificacao configurada exige VerificationResult pass."""
    from auditoria.models import SessionIO
    from verificacao.models import VerificationResult

    tenant, dept = criar_empresa()
    emp_user = criar_usuario("supervisor", dept, username="sup")
    agente = _agente(dept, gates_config={"verificacao": {"tipo": "lint_python"}})
    sessao = _sessao(agente, emp_user.employee, status="COMPLETED")
    # isola explicabilidade
    SessionIO.objects.create(session=sessao, turno=0, papel="intermediate", conteudo="x")

    r = _calcular_score_conformidade(tenant)
    assert _criterio(r, "Precisao - Verificacao")["valor"] == 0.0

    VerificationResult.objects.create(
        session=sessao,
        turn=0,
        artifact_type="lint_python",
        artifact_ref="lint_python",
        status="pass",
    )

    r = _calcular_score_conformidade(tenant)
    assert _criterio(r, "Precisao - Verificacao")["valor"] == 1.0


@pytest.mark.django_db
def test_cenario_totalmente_conforme_atinge_100():
    """Tenant com todos os criterios atendidos pontua 100 (CONFORME)."""
    from observabilidade.evals import classificar_risco_tenant
    from auditoria.models import SessionIO
    from verificacao.models import VerificationResult

    tenant, dept = criar_empresa()
    emp_user = criar_usuario("supervisor", dept, username="sup")
    agente = _agente(dept, gates_config={"verificacao": {"tipo": "lint_python"}})
    sessao = _sessao(agente, emp_user.employee, status="COMPLETED")

    SessionIO.objects.create(session=sessao, turno=0, papel="intermediate", conteudo="raciocinio")
    VerificationResult.objects.create(
        session=sessao,
        turn=0,
        artifact_type="lint_python",
        artifact_ref="lint_python",
        status="pass",
    )
    classificar_risco_tenant(tenant)

    r = _calcular_score_conformidade(tenant)
    assert r["score"] == 100.0
    assert r["classificacao"] == "CONFORME"
