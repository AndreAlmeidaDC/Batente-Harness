# TRACE: 008-alta-coesao-baixo-acoplamento | Adiciona aprovacao_expira_em ao AgentSession (P2: TTL 72h). | sha256:00000018
"""Adiciona campo de expiração de aprovação ao AgentSession.

P2 (revisão Reversa fase 5): sessões em WAITING_FOR_APPROVAL precisam
de um timestamp de expiração para o sweeper falhá-las após 72h
(3 dias corridos) sem decisão humana.
"""

from __future__ import annotations

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("agente_runtime", "0017_gates_config_dict"),
    ]

    operations = [
        migrations.AddField(
            model_name="agentsession",
            name="aprovacao_expira_em",
            field=models.DateTimeField(
                blank=True,
                help_text="Data/hora em que a decisão de WAITING_FOR_APPROVAL expira (sweeper falha a sessão)",
                null=True,
                verbose_name="Expiração da aprovação",
            ),
        ),
    ]
