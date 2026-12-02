# TRACE: 008-alta-coesao-baixo-acoplamento | Models do app de auditoria. | sha256:59164518
"""Models do app de auditoria.

SessionIO: registro de input/output por turno de sessao de agente.
Usado para rastrear raciocinio, decisoes e comunicacao completa.
"""

from django.db import models


class SessionIO(models.Model):
    """Registro de entrada/saida por turno de uma sessao de agente.

    Captura o input do usuario, output do agente, raciocinio intermediario
    e decisoes de gate ao longo da execucao.
    """

    PAPEL_CHOICES = [
        ("input", "Input do usuario"),
        ("output", "Output do agente"),
        ("intermediate", "Raciocinio intermediario"),
        ("gate_input", "Entrada de gate"),
        ("gate_output", "Decisao de gate"),
    ]

    session = models.ForeignKey(
        "agente_runtime.AgentSession",
        on_delete=models.CASCADE,
        related_name="ios",
        help_text="Sessao de execucao do agente.",
    )
    turno = models.PositiveIntegerField(
        help_text="Numero do turno de execucao.",
    )
    papel = models.CharField(
        max_length=20,
        choices=PAPEL_CHOICES,
        help_text="Tipo de registro: input, output, intermediate, gate_input, gate_output.",
    )
    conteudo = models.TextField(
        help_text="Texto do input, output ou raciocinio.",
    )
    metadata = models.JSONField(
        default=dict,
        blank=True,
        help_text="Metadados: modelo, tokens, duracao_ms, reasoning, etc.",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["session", "turno", "papel"]
        indexes = [
            models.Index(fields=["session", "turno"]),
            models.Index(fields=["papel", "created_at"]),
        ]
        verbose_name = "IO de Sessao"
        verbose_name_plural = "IOs de Sessao"

    def __str__(self):
        return f"[{self.get_papel_display()}] Turno {self.turno} - {self.session_id}"
