# TRACE: 008-alta-coesao-baixo-acoplamento | Modelos de segurança, sandbox e auditoria. | sha256:1a2ffed4
"""Modelos de segurança, sandbox e auditoria."""

import uuid

from django.db import models

from agente_runtime.models import AgentSession


class SecurityEvent(models.Model):
    """Evento de segurança imutável para auditoria."""

    TIPOS = (
        ("path_traversal", "Tentativa de path traversal"),
        ("comando_negado", "Comando fora da allowlist"),
        ("egress_negado", "Conexão de egress bloqueada"),
        ("sandbox_destruida", "Sandbox destruída"),
        ("decisao_aprovacao", "Decisão de aprovação registrada"),
        ("processamento_externo_negado", "Processamento externo negado pela política"),
        ("processamento_externo_autorizado", "Processamento externo autorizado pela política"),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    session = models.ForeignKey(
        AgentSession,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="security_events",
        verbose_name="Sessão",
    )
    event_type = models.CharField("Tipo", max_length=40, choices=TIPOS)
    action = models.CharField("Ação", max_length=255, blank=True)
    reason = models.CharField("Motivo", max_length=500)
    severity = models.CharField("Severidade", max_length=10, default="MEDIUM")
    created_at = models.DateTimeField("Criado em", auto_now_add=True)

    class Meta:
        verbose_name = "Evento de segurança"
        verbose_name_plural = "Eventos de segurança"

    def __str__(self):
        return f"{self.event_type} / {self.reason}"


class SandboxInstance(models.Model):
    """Instância de sandbox provisionada para uma sessão."""

    STATUS = (("provisioned", "Provisionada"), ("destroyed", "Destruída"))

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    session = models.ForeignKey(
        AgentSession, on_delete=models.CASCADE, related_name="sandboxes", verbose_name="Sessão"
    )
    provider = models.CharField("Provedor", max_length=20)
    instance_id = models.CharField("ID da instância", max_length=200)
    status = models.CharField("Status", max_length=20, choices=STATUS, default="provisioned")
    provisioned_at = models.DateTimeField("Provisionada em", auto_now_add=True)
    destroyed_at = models.DateTimeField("Destruída em", null=True, blank=True)

    class Meta:
        verbose_name = "Instância de sandbox"
        verbose_name_plural = "Instâncias de sandbox"

    def __str__(self):
        return f"{self.provider} / {self.instance_id}"
