# TRACE: 008-alta-coesao-baixo-acoplamento | ExecutionBroker, PolicyRule, ResourceScope | sha256:96f93148
"""Serviços de política de acesso e execução segura."""

from __future__ import annotations

from typing import Any

from django.db import transaction

from multi_tenant.models import (
    ApprovalRecord,
    Employee,
    ExecutionAuditRecord,
    ExecutionRequest,
    PolicyRule,
    ResourceScope,
)

# T125: estados terminais — reenvio não redecide nem duplica auditoria
_STATUS_TERMINAL = frozenset({"approved", "denied", "completed", "failed"})


class AccessPolicyService:
    """Avalia permissões de acesso por usuário, departamento, instância e escopo.

    A regra central é simples: apenas recursos explicitamente autorizados, em
    uma instância válida e em um departamento correto podem ser acessados.
    """

    def evaluate(
        self,
        *,
        tenant,
        user,
        department,
        machine,
        action: str,
        resource_scope: ResourceScope,
    ) -> dict[str, Any]:
        """Retorna a decisão final da política."""

        if user.id != machine.user_id:
            return {
                "decision": "deny",
                "require_approval": False,
                "risk_level": "critical",
                "reason": "Usuário e instância local não pertencem à mesma identidade autorizada.",
            }

        if tenant.id != resource_scope.tenant_id:
            return {
                "decision": "deny",
                "require_approval": False,
                "risk_level": "critical",
                "reason": "Recurso não pertence ao mesmo tenant da operação atual.",
            }

        if department.tenant_id != tenant.id:
            return {
                "decision": "deny",
                "require_approval": False,
                "risk_level": "critical",
                "reason": "Departamento não pertence ao mesmo tenant da operação atual.",
            }

        if machine.tenant_id != tenant.id:
            return {
                "decision": "deny",
                "require_approval": False,
                "risk_level": "critical",
                "reason": "Instância local não pertence ao mesmo tenant da operação atual.",
            }

        if department.name not in (resource_scope.allowed_departments or []):
            return {
                "decision": "deny",
                "require_approval": False,
                "risk_level": "high",
                "reason": f"Departamento '{department.name}' não está autorizado para o recurso '{resource_scope.name}'.",
            }

        if action not in (resource_scope.allowed_actions or []):
            return {
                "decision": "deny",
                "require_approval": False,
                "risk_level": "high",
                "reason": f"Ação '{action}' não é permitida para este escopo.",
            }

        action_name = str(action).lower()
        if action_name in {"read", "list", "download", "get"} and not resource_scope.allow_read:
            return {
                "decision": "deny",
                "require_approval": False,
                "risk_level": "high",
                "reason": f"Leitura não autorizada para o escopo '{resource_scope.name}'.",
            }

        if (
            action_name
            in {
                "write",
                "create",
                "update",
                "delete",
                "append",
                "modify",
                "upload",
                "move",
                "rename",
            }
            and not resource_scope.allow_write
        ):
            return {
                "decision": "deny",
                "require_approval": False,
                "risk_level": "critical",
                "reason": f"Escrita não autorizada para o escopo '{resource_scope.name}'. Recurso compartilhado ou em nuvem exige permissão explícita de gravação.",
            }

        rule = PolicyRule.objects.filter(
            tenant=tenant,
            department=department,
            machine=machine,
            resource_scope=resource_scope,
            action=action,
        ).first()

        if rule is None:
            return {
                "decision": "deny",
                "require_approval": False,
                "risk_level": "high",
                "reason": "Não existe regra de política explícita para este departamento, máquina e recurso.",
            }

        if rule.decision == "deny":
            return {
                "decision": "deny",
                "require_approval": False,
                "risk_level": rule.risk_level,
                "reason": rule.reason or "Acesso negado por política explícita.",
            }

        if rule.decision == "require_approval":
            return {
                "decision": "require_approval",
                "require_approval": True,
                "risk_level": rule.risk_level,
                "reason": rule.reason or "Acesso permitido apenas com aprovação humana.",
            }

        return {
            "decision": "allow",
            "require_approval": False,
            "risk_level": rule.risk_level,
            "reason": rule.reason or "Acesso permitido pela política do recurso.",
        }


class ExecutionBroker:
    """Orquestra a execução local segura e registra a evidência da operação.

    A execução real permanece no cliente local, enquanto o servidor valida a
    política, cria o pedido e persiste o histórico de auditoria.
    """

    def dispatch(
        self,
        *,
        tenant,
        user,
        department,
        machine,
        action: str,
        resource_scope: ResourceScope,
        payload: dict[str, Any] | None = None,
        session=None,
    ) -> dict[str, Any]:
        """Cria o pedido de execução local e decide se precisa de aprovação.

        Args:
            session: ``AgentSession`` (ou pk) que originou o pedido — T120.
        """
        session_obj = self._resolver_sessao(session, payload)

        policy = AccessPolicyService().evaluate(
            tenant=tenant,
            user=user,
            department=department,
            machine=machine,
            action=action,
            resource_scope=resource_scope,
        )

        request = ExecutionRequest.objects.create(
            tenant=tenant,
            user=user,
            department=department,
            machine=machine,
            resource_scope=resource_scope,
            session=session_obj,
            action=action,
            payload=payload or {},
            status="pending_policy",
            risk_level=policy.get("risk_level", "low"),
            approval_required=policy.get("require_approval", False),
        )

        resultado_base = {
            "request_id": str(request.id),
            "session_id": str(session_obj.id) if session_obj else None,
        }

        if policy["decision"] == "deny":
            request.status = "denied"
            request.save(update_fields=["status"])
            return {
                **resultado_base,
                "status": "denied",
                "approval_required": False,
                "reason": policy["reason"],
            }

        if policy["decision"] == "require_approval":
            request.status = "pending_policy"
            request.save(update_fields=["status", "approval_required"])
            ExecutionAuditRecord.objects.create(
                execution_request=request,
                outcome="pending_approval",
                details={"policy_decision": policy["decision"], "payload": payload or {}},
                masked_data={"user": str(user.id), "machine": str(machine.id)},
            )
            return {
                **resultado_base,
                "status": "pending_approval",
                "approval_required": True,
                "reason": policy["reason"],
            }

        request.status = "approved"
        request.save(update_fields=["status", "approval_required"])
        ExecutionAuditRecord.objects.create(
            execution_request=request,
            outcome="approved",
            details={"policy_decision": policy["decision"], "payload": payload or {}},
            masked_data={"user": str(user.id), "machine": str(machine.id)},
        )
        return {
            **resultado_base,
            "status": "approved",
            "approval_required": False,
            "reason": policy["reason"],
        }

    @staticmethod
    def _resolver_sessao(session, payload: dict[str, Any] | None):
        """Resolve o AgentSession a partir do arg ou do payload.session_id (T120)."""
        from agente_runtime.models import AgentSession

        candidato = session
        if candidato is None and payload:
            candidato = payload.get("session_id")
        if candidato is None:
            return None
        if isinstance(candidato, AgentSession):
            return candidato
        try:
            return AgentSession.objects.filter(pk=candidato).first()
        except (TypeError, ValueError):
            return None

    def approve_request(
        self,
        *,
        execution_request_id: str,
        approver,
        approved: bool,
        reason: str = "",
    ) -> dict[str, Any]:
        """Aprova ou rejeita um pedido pendente de aprovação.

        Idempotente (T125): reenvio sobre pedido já decidido não cria novo
        ``ApprovalRecord``/``ExecutionAuditRecord`` nem altera o status.
        """
        with transaction.atomic():
            try:
                request = ExecutionRequest.objects.select_for_update().get(pk=execution_request_id)
            except ExecutionRequest.DoesNotExist:
                return {
                    "status": "not_found",
                    "request_id": execution_request_id,
                    "approval_required": False,
                    "reason": "Pedido de execução não encontrado.",
                    "idempotent": False,
                }

            session_id = str(request.session_id) if request.session_id else None

            # T125: terminal state wins — retry/reenvio devolve o resultado já gravado
            if request.status in _STATUS_TERMINAL:
                ultima = (
                    ApprovalRecord.objects.filter(execution_request=request)
                    .order_by("-created_at")
                    .first()
                )
                return {
                    "status": request.status,
                    "request_id": str(request.id),
                    "session_id": session_id,
                    "approval_required": request.approval_required,
                    "reason": "Pedido já decidido; reenvio não altera o resultado.",
                    "idempotent": True,
                    "approval_record_id": str(ultima.id) if ultima else None,
                }

            if approver is None or not getattr(approver, "is_authenticated", False):
                return {
                    "status": "forbidden",
                    "request_id": str(request.id),
                    "session_id": session_id,
                    "approval_required": True,
                    "reason": "Aprovador não identificado.",
                    "idempotent": False,
                }

            aprovador = (
                Employee.objects.select_related("department", "governance_level")
                .filter(user_id=approver.id)
                .first()
            )
            if aprovador is None:
                return {
                    "status": "forbidden",
                    "request_id": str(request.id),
                    "session_id": session_id,
                    "approval_required": True,
                    "reason": "Aprovador sem vínculo de funcionário.",
                    "idempotent": False,
                }

            if aprovador.department.tenant_id != request.tenant_id:
                return {
                    "status": "forbidden",
                    "request_id": str(request.id),
                    "session_id": session_id,
                    "approval_required": True,
                    "reason": "Aprovador pertence a outro tenant.",
                    "idempotent": False,
                }

            if aprovador.department_id != request.department_id:
                return {
                    "status": "forbidden",
                    "request_id": str(request.id),
                    "session_id": session_id,
                    "approval_required": True,
                    "reason": "Aprovador pertence a outro departamento.",
                    "idempotent": False,
                }

            if approved:
                required_permission = {
                    "low": None,
                    "medium": "pode_executar_rotinas",
                    "high": "pode_executar_rotinas",
                    "critical": "pode_gerenciar_usuarios",
                }.get((request.risk_level or "low").lower())

                if required_permission is not None:
                    governance_level = getattr(aprovador, "governance_level", None)
                    if governance_level is None or not getattr(
                        governance_level, required_permission, False
                    ):
                        return {
                            "status": "forbidden",
                            "request_id": str(request.id),
                            "session_id": session_id,
                            "approval_required": True,
                            "reason": (
                                f"Aprovador sem nível de governança suficiente para risco '{request.risk_level}'. "
                                f"Permissão necessária: {required_permission}."
                            ),
                            "idempotent": False,
                        }

            approval = ApprovalRecord.objects.create(
                execution_request=request,
                approver=approver,
                approved=approved,
                reason=reason,
            )

            if not approved:
                request.status = "denied"
                request.approval_required = False
                request.save(update_fields=["status", "approval_required"])
                return {
                    "status": "denied",
                    "request_id": str(request.id),
                    "session_id": session_id,
                    "approval_required": False,
                    "reason": reason or "Solicitação rejeitada por aprovação humana.",
                    "approval_record_id": str(approval.id),
                    "idempotent": False,
                }

            request.status = "approved"
            request.approval_required = False
            request.save(update_fields=["status", "approval_required"])
            ExecutionAuditRecord.objects.create(
                execution_request=request,
                outcome="approved",
                details={
                    "policy_decision": "approved_by_human",
                    "approver_id": str(approver.id),
                    "reason": reason,
                },
                masked_data={"user": str(request.user_id), "machine": str(request.machine_id)},
            )
            return {
                "status": "approved",
                "request_id": str(request.id),
                "session_id": session_id,
                "approval_required": False,
                "reason": reason or "Pedido aprovado por aprovação humana.",
                "approval_record_id": str(approval.id),
                "idempotent": False,
            }

    def list_pending_requests(
        self,
        *,
        tenant,
        department=None,
        machine=None,
    ) -> list[dict[str, Any]]:
        """Lista pedidos pendentes de aprovação em ordem cronológica reversa."""

        queryset = ExecutionRequest.objects.filter(
            tenant=tenant,
            status="pending_policy",
            approval_required=True,
        )
        if department is not None:
            queryset = queryset.filter(department=department)
        if machine is not None:
            queryset = queryset.filter(machine=machine)

        itens = []
        for request in queryset.order_by("-created_at"):
            itens.append(
                {
                    "request_id": str(request.id),
                    "session_id": str(request.session_id) if request.session_id else None,
                    "user_id": str(request.user_id),
                    "department_id": str(request.department_id),
                    "machine_id": str(request.machine_id),
                    "action": request.action,
                    "status": request.status,
                    "risk_level": request.risk_level,
                    "approval_required": request.approval_required,
                    "payload": request.payload,
                    "created_at": request.created_at.isoformat(),
                }
            )
        return itens
