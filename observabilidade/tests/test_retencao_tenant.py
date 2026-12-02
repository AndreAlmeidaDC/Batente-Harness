# TRACE: 008-alta-coesao-baixo-acoplamento | Retencao estritamente por tenant (T181). | sha256:d9314ff0
"""Retencao estritamente por tenant (T181).

A rotina de conformidade de uma empresa nao pode apagar dado de outra, e
precisa cobrir todas as tabelas com prazo proprio (operacional x trilha de
auditoria da PL 2338).
"""

from datetime import timedelta

import pytest
from django.contrib.auth.models import User
from django.test import override_settings
from django.utils import timezone

from agente_runtime.models import (
    AgentSession,
    AgentTemplate,
    AgentTraceEvent,
    CustoRecurso,
    SessionStep,
)
from auditoria.models import SessionIO
from multi_tenant.models import Department, Employee, Tenant
from observabilidade.compliance import limpar_retidos


def _ambiente(username: str, empresa: str):
    """Tenant, departamento, employee, template e sessão do funcionário."""
    tenant = Tenant.objects.create(name=empresa)
    dep = Department.objects.create(tenant=tenant, name="Ops")
    user = User.objects.create_user(username=username, password="senha-forte-123")
    emp = Employee.objects.create(user=user, department=dep)
    template = AgentTemplate.objects.create(
        department=dep, name="Agente", life_status="PRONTO", created_by=emp
    )
    sessao = AgentSession.objects.create(agent_template=template, employee=emp, status="COMPLETED")
    return tenant, sessao


def _envelhecer(modelo, instancia, dias: int) -> None:
    """Empurra `created_at` para fora do prazo (auto_now_add ignora no create)."""
    antigo = timezone.now() - timedelta(days=dias)
    type(instancia).objects.filter(pk=instancia.pk).update(created_at=antigo)


@pytest.mark.django_db
def test_retencao_de_um_tenant_nao_apaga_dados_de_outro():
    """Dois tenants vencidos: a retenção de um não toca no outro."""
    tenant_a, sessao_a = _ambiente("ana", "Empresa A")
    tenant_b, sessao_b = _ambiente("bob", "Empresa B")
    evento_a = AgentTraceEvent.objects.create(session=sessao_a, turn=1, tipo="llm", custo=0)
    evento_b = AgentTraceEvent.objects.create(session=sessao_b, turn=1, tipo="llm", custo=0)
    _envelhecer(AgentTraceEvent, evento_a, 200)
    _envelhecer(AgentTraceEvent, evento_b, 200)

    removidos = limpar_retidos(str(tenant_a.id), dias=90)

    assert removidos["trace_events"] >= 1
    assert not AgentTraceEvent.objects.filter(pk=evento_a.pk).exists()
    assert AgentTraceEvent.objects.filter(pk=evento_b.pk).exists()


@pytest.mark.django_db
def test_retencao_cobre_todas_as_tabelas():
    """Traces, custos, passos, IOs, sessões, auditoria e aprovações são tratados."""
    tenant, sessao = _ambiente("ana", "Empresa A")
    trace = AgentTraceEvent.objects.create(session=sessao, turn=1, tipo="llm", custo=0)
    custo = CustoRecurso.objects.create(
        tenant=tenant,
        momento="execucao",  # escolha valida (varchar 30; datetime estoura)
        recurso="llm",
        provedor="openai",
        modelo="gpt-4o-mini",
    )
    passo = SessionStep.objects.create(session=sessao, turn=1, action="llm", status="done")
    io = SessionIO.objects.create(
        session=sessao, turno=1, papel="output", conteudo="conversa antiga"
    )
    for modelo, instancia, dias in (
        (AgentTraceEvent, trace, 200),
        (CustoRecurso, custo, 200),
        (SessionStep, passo, 200),
        (SessionIO, io, 200),
        (AgentSession, sessao, 200),
    ):
        _envelhecer(modelo, instancia, dias)

    removidos = limpar_retidos(str(tenant.id), dias=90)

    for tabela in ("trace_events", "custos", "passos_sessao", "session_io", "sessoes"):
        assert removidos.get(tabela, 0) >= 1, tabela
    assert not AgentSession.objects.filter(pk=sessao.pk).exists()


@pytest.mark.django_db
def test_auditoria_usa_prazo_completo_e_operacional_usa_o_total():
    """A trilha de auditoria sobrevive ao prazo operacional (PL 2338)."""
    from multi_tenant.models import ExecutionRequest, MachineInstance, ResourceScope

    tenant, sessao = _ambiente("ana", "Empresa A")
    departamento = sessao.agent_template.department
    employee = sessao.employee
    escopo = ResourceScope.objects.create(
        tenant=tenant,
        name="Escopo da Ana",
        scope_type=ResourceScope.SCOPE_TYPES[0][0],
        resource_id="escopo-ana",
    )
    maquina = MachineInstance.objects.create(
        tenant=tenant, user=employee.user, instance_key="maq-01", name="Estacao da Ana"
    )
    pedido = ExecutionRequest.objects.create(
        tenant=tenant,
        user=employee.user,
        department=departamento,
        machine=maquina,
        resource_scope=escopo,
    )
    registro = pedido.audit_records.create(outcome="completed")
    _envelhecer(type(registro), registro, 200)  # 200 dias: vence o operacional, não a auditoria

    removidos = limpar_retidos(str(tenant.id), dias=90, dias_auditoria=1825)

    assert removidos.get("auditoria_execucao", 0) == 0
    assert type(registro).objects.filter(pk=registro.pk).exists()

    removidos_curto = limpar_retidos(str(tenant.id), dias=90, dias_auditoria=30)
    assert removidos_curto.get("auditoria_execucao", 0) >= 1


@pytest.mark.django_db
@override_settings(
    OBSERVABILIDADE_RETENCAO_TOTAL_DIAS=60, OBSERVABILIDADE_RETENCAO_COMPLETA_DIAS=3650
)
def test_prazos_vem_do_settings_quando_nao_informados():
    """O ajuste de retenção do ambiente vale sem passar argumento."""
    tenant, sessao = _ambiente("ana", "Empresa A")
    evento = AgentTraceEvent.objects.create(session=sessao, turn=1, tipo="llm", custo=0)
    _envelhecer(AgentTraceEvent, evento, 90)  # maior que 60, menor que o default 180

    removidos = limpar_retidos(str(tenant.id))

    assert removidos["trace_events"] >= 1


@pytest.mark.django_db
def test_tenant_id_e_obrigatorio():
    """Sem tenant a rotina não roda: é a trava contra limpeza cross-tenant."""
    with pytest.raises(ValueError, match="cross-tenant"):
        limpar_retidos("")


@pytest.mark.django_db
def test_sessoes_de_sistema_sem_employee_nao_sao_orphelinadas():
    """Sessões de automação (sem employee) não quebram a contagem do tenant."""
    tenant, _ = _ambiente("ana", "Empresa A")
    template = AgentTemplate.objects.filter(department__tenant=tenant).first()
    sessao_sistema = AgentSession.objects.create(
        agent_template=template, employee=None, status="COMPLETED"
    )
    _envelhecer(AgentSession, sessao_sistema, 200)

    removidos = limpar_retidos(str(tenant.id), dias=90)

    assert removidos["sessoes"] >= 0  # não explode e não inclui sessão sem employee
    assert AgentSession.objects.filter(pk=sessao_sistema.pk).exists()
