# TRACE: 008-alta-coesao-baixo-acoplamento | Modelos do app verificacao. | sha256:032baee3
"""Modelos do app verificacao."""

import uuid

from django.db import models

from agente_runtime.models import AgentSession


class VerificationResult(models.Model):
    """Resultado de verificação de artefato gerado pelo agente."""

    STATUS = (("pass", "Passou"), ("fail", "Falhou"))

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    session = models.ForeignKey(
        AgentSession, on_delete=models.CASCADE, related_name="verifications", verbose_name="Sessão"
    )
    turn = models.PositiveIntegerField("Turno")
    artifact_type = models.CharField("Tipo de artefato", max_length=50)
    artifact_ref = models.CharField("Referência do artefato", max_length=255)
    status = models.CharField("Status", max_length=10, choices=STATUS)
    details = models.JSONField("Detalhes", default=dict, blank=True)
    correction_cycles = models.PositiveIntegerField("Ciclos de correção", default=0)

    class Meta:
        verbose_name = "Resultado de verificação"
        verbose_name_plural = "Resultados de verificação"

    def __str__(self):
        return f"{self.session_id} / {self.artifact_type} / {self.status}"
