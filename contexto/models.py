# TRACE: 008-alta-coesao-baixo-acoplamento | Modelos do pipeline de contexto. | sha256:bb9339ea
"""Modelos do pipeline de contexto."""

import uuid

from django.db import models

from agente_runtime.models import AgentSession, AgentTemplate


class ContextProfile(models.Model):
    """Cache do contexto montado por template de agente."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    agent_template = models.ForeignKey(
        AgentTemplate,
        on_delete=models.CASCADE,
        related_name="context_profiles",
        verbose_name="Agente",
    )
    provider = models.CharField("Provedor", max_length=50)
    stable_hash = models.CharField("Hash estável", max_length=64)
    last_mount_ms = models.PositiveBigIntegerField("Última montagem (ms)", default=0)

    class Meta:
        verbose_name = "Perfil de contexto"
        verbose_name_plural = "Perfis de contexto"

    def __str__(self):
        return f"Contexto {self.agent_template.name} ({self.provider})"


class CompactionEvent(models.Model):
    """Registro de compactação aplicada a uma sessão."""

    NIVEL = (("truncate", "Truncar"), ("prune", "Podar"), ("summarize", "Sumarizar"))

    id = models.BigAutoField(primary_key=True)
    session = models.ForeignKey(
        AgentSession, on_delete=models.CASCADE, related_name="compactions", verbose_name="Sessão"
    )
    level = models.CharField("Nível", max_length=20, choices=NIVEL)
    reason = models.CharField("Motivo", max_length=200)
    tokens_saved = models.PositiveIntegerField("Tokens salvos", default=0)
    created_at = models.DateTimeField("Criado em", auto_now_add=True)

    class Meta:
        verbose_name = "Evento de compactação"
        verbose_name_plural = "Eventos de compactação"

    def __str__(self):
        return f"{self.session_id} / {self.level}"
