"""Testes de isolamento multi-tenant do Harness Base PME."""

import pytest
from django.contrib.auth import get_user_model

from multi_tenant.models import (
    ApprovalRecord,
    Department,
    ExecutionAuditRecord,
    ExecutionRequest,
    MachineInstance,
    PolicyRule,
    ResourceScope,
    Tenant,
)
from multi_tenant.services import AccessPolicyService, ExecutionBroker

User = get_user_model()


@pytest.mark.django_db
def test_cross_tenant_nao_vaza_por_manager():
    """O manager de escopo deve isolar consultas entre tenants."""
    tenant_a = Tenant.objects.create(name="Empresa A")
    tenant_b = Tenant.objects.create(name="Empresa B")

    Department.objects.create(tenant=tenant_a, name="Financeiro A")
    Department.objects.create(tenant=tenant_b, name="Financeiro B")

    deps_a = list(Department.objects.tenant(tenant_a.id))
    deps_b = list(Department.objects.tenant(tenant_b.id))

    assert len(deps_a) == 1
    assert len(deps_b) == 1
    assert deps_a[0].tenant_id == tenant_a.id
    assert deps_b[0].tenant_id == tenant_b.id


@pytest.mark.django_db
def test_cross_department_filtra_corretamente():
    """A consulta por departamento deve ser restrita ao tenant dono."""
    tenant = Tenant.objects.create(name="Empresa A")
    dep_fin = Department.objects.create(tenant=tenant, name="Financeiro")
    dep_ops = Department.objects.create(tenant=tenant, name="Operações")

    financeiros = list(Department.objects.tenant(tenant.id).filter(pk=dep_fin.id))
    operacoes = list(Department.objects.tenant(tenant.id).filter(pk=dep_ops.id))

    assert [d.name for d in financeiros] == ["Financeiro"]
    assert [d.name for d in operacoes] == ["Operações"]


@pytest.mark.django_db
def test_tenant_suspenso_nao_inicia_sessao():
    """Tenant com status diferente de ACTIVE não pode operar agentes."""
    tenant = Tenant.objects.create(name="Empresa Inadimplente", active_plan_status="PAST_DUE")

    assert tenant.is_active() is False
    assert tenant.active_plan_status == "PAST_DUE"


@pytest.mark.django_db
def test_policy_allows_only_authorized_scope_for_department():
    """Acesso deve ser permitido apenas se o diretório e o departamento estiverem autorizados."""
    tenant = Tenant.objects.create(name="Empresa Financeira")
    dept_fin = Department.objects.create(tenant=tenant, name="Financeiro")
    user = User.objects.create_user(username="analista", password="secret")
    machine = MachineInstance.objects.create(
        tenant=tenant,
        user=user,
        instance_key="pc-fin-01",
        name="PC Financeiro",
    )
    scope = ResourceScope.objects.create(
        tenant=tenant,
        name="Financeiro compartilhado",
        scope_type="network_share",
        resource_id="share-financeiro-01",
        path="\\\\servidor\\financeiro",
        allowed_departments=["Financeiro"],
        allowed_actions=["read"],
        allow_read=True,
        allow_write=False,
    )
    PolicyRule.objects.create(
        tenant=tenant,
        resource_scope=scope,
        department=dept_fin,
        machine=machine,
        action="read",
        decision="allow",
        risk_level="low",
    )

    decision = AccessPolicyService().evaluate(
        tenant=tenant,
        user=user,
        department=dept_fin,
        machine=machine,
        action="read",
        resource_scope=scope,
    )

    assert decision["decision"] == "allow"
    assert decision["require_approval"] is False


@pytest.mark.django_db
def test_policy_denies_cross_department_access_to_shared_folder():
    """Um departamento não pode ler recursos reservados a outro setor sem autorização explícita."""
    tenant = Tenant.objects.create(name="Empresa Multi Setor")
    dept_fin = Department.objects.create(tenant=tenant, name="Financeiro")
    dept_rh = Department.objects.create(tenant=tenant, name="RH")
    user = User.objects.create_user(username="rh_user", password="secret")
    machine = MachineInstance.objects.create(
        tenant=tenant,
        user=user,
        instance_key="pc-rh-01",
        name="PC RH",
    )
    scope = ResourceScope.objects.create(
        tenant=tenant,
        name="Financeiro compartilhado",
        scope_type="network_share",
        resource_id="share-financeiro-01",
        path="\\\\servidor\\financeiro",
        allowed_departments=["Financeiro"],
        allowed_actions=["read"],
        allow_read=True,
        allow_write=False,
    )
    PolicyRule.objects.create(
        tenant=tenant,
        resource_scope=scope,
        department=dept_fin,
        machine=machine,
        action="read",
        decision="allow",
        risk_level="low",
    )

    decision = AccessPolicyService().evaluate(
        tenant=tenant,
        user=user,
        department=dept_rh,
        machine=machine,
        action="read",
        resource_scope=scope,
    )

    assert decision["decision"] == "deny"
    assert decision["require_approval"] is False
    assert "Financeiro" in decision["reason"] or "autorizado" in decision["reason"].lower()


@pytest.mark.django_db
def test_policy_requires_approval_for_high_risk_write_in_scope():
    """Ações de alto risco devem exigir aprovação humana mesmo quando o recurso é válido."""
    tenant = Tenant.objects.create(name="Empresa Alto Risco")
    dept_fin = Department.objects.create(tenant=tenant, name="Financeiro")
    user = User.objects.create_user(username="contador", password="secret")
    machine = MachineInstance.objects.create(
        tenant=tenant,
        user=user,
        instance_key="pc-cont-01",
        name="PC Contabilidade",
    )
    scope = ResourceScope.objects.create(
        tenant=tenant,
        name="Contas a pagar",
        scope_type="local",
        resource_id="local-financeiro-01",
        path="/srv/empresa/financeiro",
        allowed_departments=["Financeiro"],
        allowed_actions=["write"],
        allow_read=True,
        allow_write=True,
    )
    PolicyRule.objects.create(
        tenant=tenant,
        resource_scope=scope,
        department=dept_fin,
        machine=machine,
        action="write",
        decision="require_approval",
        risk_level="high",
    )

    decision = AccessPolicyService().evaluate(
        tenant=tenant,
        user=user,
        department=dept_fin,
        machine=machine,
        action="write",
        resource_scope=scope,
    )

    assert decision["decision"] == "require_approval"
    assert decision["require_approval"] is True
    assert decision["risk_level"] == "high"


@pytest.mark.django_db
def test_policy_denies_write_on_shared_or_cloud_scope_when_write_disabled():
    """Escopos compartilhados ou em nuvem devem respeitar a flag explícita de escrita."""
    tenant = Tenant.objects.create(name="Empresa Compartilhada")
    dept_fin = Department.objects.create(tenant=tenant, name="Financeiro")
    user = User.objects.create_user(username="share_user", password="secret")
    machine = MachineInstance.objects.create(
        tenant=tenant,
        user=user,
        instance_key="pc-share-01",
        name="PC Compartilhado",
    )
    scope = ResourceScope.objects.create(
        tenant=tenant,
        name="Drive compartilhado",
        scope_type="cloud",
        resource_id="cloud-drive-01",
        path="https://cloud.example.com/shared",
        allowed_departments=["Financeiro"],
        allowed_actions=["read", "write"],
        allow_read=True,
        allow_write=False,
    )
    PolicyRule.objects.create(
        tenant=tenant,
        resource_scope=scope,
        department=dept_fin,
        machine=machine,
        action="write",
        decision="allow",
        risk_level="medium",
    )

    decision = AccessPolicyService().evaluate(
        tenant=tenant,
        user=user,
        department=dept_fin,
        machine=machine,
        action="write",
        resource_scope=scope,
    )

    assert decision["decision"] == "deny"
    assert decision["require_approval"] is False
    assert decision["risk_level"] in {"high", "critical"}
    assert "escrita" in decision["reason"].lower()


@pytest.mark.django_db
def test_execution_broker_builds_approved_local_request():
    """Execução local deve criar um pedido aprovado quando a política e o escopo forem válidos."""
    tenant = Tenant.objects.create(name="Empresa Local")
    dept_fin = Department.objects.create(tenant=tenant, name="Financeiro")
    user = User.objects.create_user(username="local_user", password="secret")
    machine = MachineInstance.objects.create(
        tenant=tenant,
        user=user,
        instance_key="pc-local-01",
        name="PC Local",
    )
    scope = ResourceScope.objects.create(
        tenant=tenant,
        name="Pasta local financeira",
        scope_type="local",
        resource_id="local-fin-01",
        path="/srv/empresa/financeiro",
        allowed_departments=["Financeiro"],
        allowed_actions=["read"],
        allow_read=True,
        allow_write=False,
    )
    PolicyRule.objects.create(
        tenant=tenant,
        resource_scope=scope,
        department=dept_fin,
        machine=machine,
        action="read",
        decision="allow",
        risk_level="low",
    )

    result = ExecutionBroker().dispatch(
        tenant=tenant,
        user=user,
        department=dept_fin,
        machine=machine,
        action="read",
        resource_scope=scope,
        payload={"path": "/srv/empresa/financeiro/relatorio.txt"},
    )

    assert result["status"] == "approved"
    assert result["request_id"] is not None
    assert ExecutionRequest.objects.filter(pk=result["request_id"]).exists()
    assert ExecutionAuditRecord.objects.filter(execution_request_id=result["request_id"]).exists()


@pytest.mark.django_db
def test_execution_broker_requires_approval_for_high_risk_write():
    """Execução de risco alto deve ficar pendente de aprovação e não executar automaticamente."""
    tenant = Tenant.objects.create(name="Empresa Aprovação")
    dept_fin = Department.objects.create(tenant=tenant, name="Financeiro")
    user = User.objects.create_user(username="aprovador", password="secret")
    machine = MachineInstance.objects.create(
        tenant=tenant,
        user=user,
        instance_key="pc-aprovacao-01",
        name="PC Aprovação",
    )
    scope = ResourceScope.objects.create(
        tenant=tenant,
        name="Arquivo financeiro crítico",
        scope_type="local",
        resource_id="local-fin-critico",
        path="/srv/empresa/financeiro/critico",
        allowed_departments=["Financeiro"],
        allowed_actions=["write"],
        allow_read=True,
        allow_write=True,
    )
    PolicyRule.objects.create(
        tenant=tenant,
        resource_scope=scope,
        department=dept_fin,
        machine=machine,
        action="write",
        decision="require_approval",
        risk_level="high",
    )

    result = ExecutionBroker().dispatch(
        tenant=tenant,
        user=user,
        department=dept_fin,
        machine=machine,
        action="write",
        resource_scope=scope,
        payload={"path": "/srv/empresa/financeiro/critico/arquivo.txt", "content": "novo"},
    )

    assert result["status"] == "pending_approval"
    assert result["approval_required"] is True
    assert ExecutionRequest.objects.filter(pk=result["request_id"]).exists()


@pytest.mark.django_db
def test_execution_broker_completes_approved_request_after_human_decision():
    """Uma aprovação humana deve fechar o pedido e registrar a decisão para auditoria."""
    tenant = Tenant.objects.create(name="Empresa Aprovacao Final")
    dept_fin = Department.objects.create(tenant=tenant, name="Financeiro")
    approver = User.objects.create_user(username="aprovador_final", password="secret")
    user = User.objects.create_user(username="usuario_local", password="secret")
    machine = MachineInstance.objects.create(
        tenant=tenant,
        user=user,
        instance_key="pc-final-01",
        name="PC Final",
    )
    scope = ResourceScope.objects.create(
        tenant=tenant,
        name="Arquivo financeiro crítico",
        scope_type="local",
        resource_id="local-fin-critico-final",
        path="/srv/empresa/financeiro/critico",
        allowed_departments=["Financeiro"],
        allowed_actions=["write"],
        allow_read=True,
        allow_write=True,
    )
    PolicyRule.objects.create(
        tenant=tenant,
        resource_scope=scope,
        department=dept_fin,
        machine=machine,
        action="write",
        decision="require_approval",
        risk_level="high",
    )

    pending = ExecutionBroker().dispatch(
        tenant=tenant,
        user=user,
        department=dept_fin,
        machine=machine,
        action="write",
        resource_scope=scope,
        payload={"path": "/srv/empresa/financeiro/critico/arquivo.txt", "content": "novo"},
    )

    result = ExecutionBroker().approve_request(
        execution_request_id=pending["request_id"],
        approver=approver,
        approved=True,
        reason="Aprovação de operação sensível conferida.",
    )

    request = ExecutionRequest.objects.get(pk=pending["request_id"])
    assert result["status"] == "approved"
    assert request.status == "approved"
    assert ApprovalRecord.objects.filter(
        execution_request=request,
        approver=approver,
        approved=True,
    ).exists()
    assert ExecutionAuditRecord.objects.filter(
        execution_request=request,
        outcome="approved",
    ).exists()


@pytest.mark.django_db
def test_execution_broker_lists_pending_requests_for_approval_queue():
    """O broker deve expor a fila de execuções pendentes para aprovação humana."""
    tenant = Tenant.objects.create(name="Empresa Fila")
    dept_fin = Department.objects.create(tenant=tenant, name="Financeiro")
    user = User.objects.create_user(username="fila_user", password="secret")
    machine = MachineInstance.objects.create(
        tenant=tenant,
        user=user,
        instance_key="pc-fila-01",
        name="PC Fila",
    )
    scope = ResourceScope.objects.create(
        tenant=tenant,
        name="Arquivo fila",
        scope_type="local",
        resource_id="local-fila-01",
        path="/srv/empresa/financeiro/fila",
        allowed_departments=["Financeiro"],
        allowed_actions=["write"],
        allow_read=True,
        allow_write=True,
    )
    PolicyRule.objects.create(
        tenant=tenant,
        resource_scope=scope,
        department=dept_fin,
        machine=machine,
        action="write",
        decision="require_approval",
        risk_level="high",
    )

    ExecutionBroker().dispatch(
        tenant=tenant,
        user=user,
        department=dept_fin,
        machine=machine,
        action="write",
        resource_scope=scope,
        payload={"path": "/srv/empresa/financeiro/fila/arquivo.txt", "content": "novo"},
    )

    fila = ExecutionBroker().list_pending_requests(tenant=tenant, department=dept_fin)

    assert len(fila) == 1
    assert fila[0]["status"] == "pending_policy"
    assert fila[0]["approval_required"] is True