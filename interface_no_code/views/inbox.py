# TRACE: 008-alta-coesao-baixo-acoplamento | Views inbox: aprovações e inbox | sha256:f6a7b8c9
"""Views de inbox de aprovações e decisões.

Este módulo contém views para o inbox de aprovações: listagem, aprovação, rejeição e edição.
Responsabilidade: Inbox de aprovações, decisões de aprovação/rejeição/edição.
"""

from __future__ import annotations

import json
import logging

from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods
from types import SimpleNamespace

from interface_no_code.inbox import InboxDeAprovacao, PedidoNaoPendente
from interface_no_code.models import ApprovalRequest
from multi_tenant.models import Department, Employee, ExecutionRequest
from multi_tenant.services import ExecutionBroker

logger = logging.getLogger(__name__)


@login_required
def inbox_aprovacao(request):
    """Inbox de pedidos de aprovação pendentes do funcionário."""
    employee = getattr(request.user, "employee", None)
    if employee is None:
        return render(request, "interface_no_code/inbox.html", {"pendentes": []})

    tenant = employee.get_tenant()
    pedidos_execucao = ExecutionRequest.objects.filter(
        tenant=tenant,
        department=employee.department,
        status="pending_policy",
        approval_required=True,
    ).order_by("-created_at")

    pendentes = []
    for pedido in pedidos_execucao:
        pendentes.append(
            SimpleNamespace(
                id=pedido.id,
                action_description=f"{pedido.action} em {pedido.resource_scope.name}",
                proposed_payload=pedido.payload,
                status=pedido.status,
                risk_level=pedido.risk_level,
                created_at=pedido.created_at,
                action=pedido.action,
                resource_scope=pedido.resource_scope,
                payload=pedido.payload,
                source="execution_request",
            )
        )

    pendentes.extend(InboxDeAprovacao.pendentes_do_funcionario(employee.id))
    return render(request, "interface_no_code/inbox.html", {"pendentes": pendentes})


@login_required
@require_http_methods(["POST"])
def decidir_aprovacao(request, request_id, acao):
    """Executa Aprovar/Editar/Rejeitar no pedido."""
    execution_request = ExecutionRequest.objects.filter(pk=request_id).first()
    if execution_request is not None:
        feedback = request.POST.get("feedback", "")
        if acao == "aprovar":
            ExecutionBroker().approve_request(
                execution_request_id=str(execution_request.id),
                approver=request.user,
                approved=True,
                reason=feedback or "Aprovado pelo supervisor no inbox.",
            )
        elif acao == "rejeitar":
            ExecutionBroker().approve_request(
                execution_request_id=str(execution_request.id),
                approver=request.user,
                approved=False,
                reason=feedback or "Rejeitado pelo supervisor no inbox.",
            )
        elif acao == "editar":
            novo_payload = request.POST.get("novo_payload")
            if novo_payload:
                try:
                    payload = json.loads(novo_payload)
                except json.JSONDecodeError:
                    payload = {"novo_payload": novo_payload}
                execution_request.payload = payload
                execution_request.save(update_fields=["payload"])
            ExecutionBroker().approve_request(
                execution_request_id=str(execution_request.id),
                approver=request.user,
                approved=True,
                reason=(request.POST.get("feedback", "") or "Payload ajustado e aprovado pelo supervisor."),
            )
        return redirect("interface_no_code:inbox_aprovacao")

    inbox = InboxDeAprovacao()
    try:
        if acao == "aprovar":
            inbox.aprovar(request_id)
        elif acao == "rejeitar":
            inbox.rejeitar(request_id, request.POST.get("feedback", ""))
        elif acao == "editar":
            inbox.editar(request_id, {"novo_payload": request.POST.get("novo_payload", "")})
    except PedidoNaoPendente:
        logger.warning("Tentativa de decidir pedido já decidido: %s", request_id)
    return redirect("interface_no_code:inbox_aprovacao")