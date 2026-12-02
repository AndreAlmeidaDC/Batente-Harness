# TRACE: 008-alta-coesao-baixo-acoplamento | Serviço do Inbox de aprovação humana. | sha256:46e20e9b
"""Serviço do Inbox de aprovação humana.

Implementa Aprovar, Editar e Rejeitar. Toda decisão gera SecurityEvent
imutável e, ao decidir, descongela a sessão via Celery.
"""

import logging

from django.utils import timezone

from agente_runtime.models import AgentSession
from agente_runtime.tasks import retomar_sessao
from interface_no_code.models import ApprovalRequest
from permissoes.models import SecurityEvent

logger = logging.getLogger(__name__)


class PedidoNaoPendente(Exception):
    """O pedido já foi decidido."""


class InboxDeAprovacao:
    """Gerencia o ciclo de vida dos pedidos de aprovação."""

    @staticmethod
    def pendentes_do_funcionario(employee_id):
        """Lista os pedidos pendentes do funcionário."""
        return ApprovalRequest.objects.filter(employee_id=employee_id, status="PENDING")

    def _garantir_pendente(self, request):
        if request.status != "PENDING":
            raise PedidoNaoPendente(f"Pedido {request.id} já foi decidido.")

    def _finalizar(self, request, decisao):
        request.decided_at = timezone.now()
        request.save(update_fields=["status", "decided_at", "edited_payload", "rejection_feedback"])
        SecurityEvent.objects.create(
            session=request.session,
            event_type="decisao_aprovacao",
            action=request.action_description,
            reason=f"decisão: {request.status}",
            severity="LOW",
        )
        self._descongelar_sessao(request.session_id, decisao)

    def _descongelar_sessao(self, session_id, decisao):
        """Retoma a sessão após a decisão via checkpointer (Command resume)."""
        sessao = AgentSession.objects.get(pk=session_id)
        if sessao.status == "WAITING_FOR_APPROVAL":
            retomar_sessao.delay(str(session_id), decisao)

    def aprovar(self, request_id):
        """Aprova o pedido."""
        request = ApprovalRequest.objects.get(pk=request_id)
        self._garantir_pendente(request)
        request.status = "APPROVED"
        self._finalizar(request, {"aprovado": True})
        return request

    def editar(self, request_id, novo_payload):
        """Edita o payload antes de aprovar."""
        request = ApprovalRequest.objects.get(pk=request_id)
        self._garantir_pendente(request)
        request.status = "EDITED"
        request.edited_payload = novo_payload
        self._finalizar(request, {"aprovado": True, "edited_payload": novo_payload})
        return request

    def rejeitar(self, request_id, feedback):
        """Rejeita o pedido com feedback."""
        request = ApprovalRequest.objects.get(pk=request_id)
        self._garantir_pendente(request)
        request.status = "REJECTED"
        request.rejection_feedback = feedback
        self._finalizar(request, {"aprovado": False, "motivo": feedback})
        return request
