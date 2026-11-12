# TRACE: 008-alta-coesao-baixo-acoplamento | Circuit breaker e retry A2A. | sha256:00000003
"""Adiciona circuit breaker e retry ao A2aAgentCard.

- consecutive_failures: contador de falhas
- circuit_breaker_aberto_em: timestamp de bloqueio
- timeout_s: timeout por chamada
- max_retries: maximo de tentativas de retry
"""

from __future__ import annotations

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("a2a_hub", "0002_migrar_auth_config_key_para_vault"),
    ]

    operations = [
        migrations.AddField(
            model_name="a2aagentcard",
            name="circuit_breaker_aberto_em",
            field=models.DateTimeField(
                blank=True,
                help_text="Quando preenchido, chamadas sao bloqueadas ate este horario.",
                null=True,
                verbose_name="Circuit breaker aberto em",
            ),
        ),
        migrations.AddField(
            model_name="a2aagentcard",
            name="consecutive_failures",
            field=models.PositiveIntegerField(default=0, verbose_name="Falhas consecutivas"),
        ),
        migrations.AddField(
            model_name="a2aagentcard",
            name="max_retries",
            field=models.PositiveIntegerField(
                default=2,
                help_text="Numero de tentativas de retry em caso de falha transitoria.",
                verbose_name="Maximo de tentativas",
            ),
        ),
        migrations.AddField(
            model_name="a2aagentcard",
            name="timeout_s",
            field=models.PositiveIntegerField(
                default=30,
                help_text="Timeout em segundos para chamadas A2A a este agente.",
                verbose_name="Timeout (s)",
            ),
        ),
    ]
