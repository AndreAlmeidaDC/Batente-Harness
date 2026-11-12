# TRACE: 008-alta-coesao-baixo-acoplamento | Modelos da interface no-code. | sha256:ac0af5e6
"""Modelos da interface no-code."""

import uuid

from django.db import models
from django.utils import timezone

from agente_runtime.models import AgentSession, AgentTemplate
from multi_tenant.models import Employee


class ApprovalRequest(models.Model):
    """Pedido de aprovação humana de uma ação mutável do agente."""

    STATUS = (
        ("PENDING", "Pendente"),
        ("APPROVED", "Aprovada"),
        ("EDITED", "Editada"),
        ("REJECTED", "Rejeitada"),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    session = models.ForeignKey(
        AgentSession, on_delete=models.CASCADE, related_name="approvals", verbose_name="Sessão"
    )
    employee = models.ForeignKey(
        Employee,
        on_delete=models.PROTECT,
        related_name="approval_requests",
        verbose_name="Funcionário",
    )
    action_description = models.CharField("Descrição da ação", max_length=255)
    proposed_payload = models.JSONField("Payload proposto", default=dict)
    status = models.CharField("Status", max_length=20, choices=STATUS, default="PENDING")
    edited_payload = models.JSONField("Payload editado", default=dict, blank=True)
    rejection_feedback = models.TextField("Feedback de rejeição", blank=True)
    decided_at = models.DateTimeField("Decidida em", null=True, blank=True)

    class Meta:
        verbose_name = "Pedido de aprovação"
        verbose_name_plural = "Pedidos de aprovação"
        indexes = [
            models.Index(fields=["employee", "status"]),
        ]

    def __str__(self):
        return f"{self.action_description} / {self.get_status_display()}"
