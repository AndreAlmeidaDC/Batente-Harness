# TRACE: 008-alta-coesao-baixo-acoplamento | Modelos do app de anonimização LGPD. | sha256:eff25146
"""Modelos do app de anonimização LGPD.

Mantido intencionalmente enxuto: a lógica reside nos services para manter
coesão e baixo acoplamento. Inclui registro de mapeamento reversível
(máscara → valor original) para pré/pós-processamento de chamadas LLM
e registro de eventos para relatório de conformidade.
"""

from django.db import models
from django.utils import timezone


class RegraAnonimizacao(models.Model):
    """Regras de anonimização por tipo de dado sensível (LGPD Art. 11)."""

    TIPO_CHOICES = [
        ("cpf", "CPF"),
        ("cnpj", "CNPJ"),
        ("rg", "RG"),
        ("telefone", "Telefone"),
        ("email", "E-mail"),
        ("endereco", "Endereço"),
        ("nome", "Nome próprio"),
        ("senha", "Senha"),
        ("cartao_credito", "Cartão de crédito"),
    ]

    tipo = models.CharField("Tipo de dado", max_length=20, choices=TIPO_CHOICES, unique=True)
    ativo = models.BooleanField("Ativo", default=True)
    mascara = models.CharField("Máscara de substituição", max_length=100, default="[REMOVIDO]")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Regra de anonimização"
        verbose_name_plural = "Regras de anonimização"

    def __str__(self):
        return f"{self.get_tipo_display()} → {self.mascara}"


class EventoAnonimizacao(models.Model):
    """Registro de evento de anonimização para relatório de conformidade (LGPD Art. 15/26)."""

    tenant_id = models.CharField("Tenant", max_length=36, db_index=True)
    tipo_dado = models.CharField("Tipo de dado", max_length=30)
    mascara_utilizada = models.CharField("Máscara utilizada", max_length=100)
    valor_original_hash = models.CharField(
        "Hash do valor original (SHA-256, primeiros 16)",
        max_length=16,
        help_text="Não permite reconstruir o valor original.",
    )
    contexto = models.CharField(
        "Contexto",
        max_length=50,
        help_text="Ex: llm_prompt, llm_resposta, log_rastreio, exportacao",
    )
    criado_em = models.DateTimeField("Criado em", auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "Evento de anonimização"
        verbose_name_plural = "Eventos de anonimização"
        ordering = ["-criado_em"]
        indexes = [
            models.Index(fields=["tenant_id", "criado_em"]),
            models.Index(fields=["tipo_dado", "criado_em"]),
        ]

    def __str__(self):
        return f"{self.tipo_dado} → {self.mascara_utilizada} ({self.criado_em})"
