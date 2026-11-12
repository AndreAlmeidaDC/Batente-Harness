# TRACE: 008-alta-coesao-baixo-acoplamento | Health check automático e circuit breaker MCP. | sha256:00000007
"""Adiciona health check automático e circuit breaker ao McpServerConnector.

- health_check_interval_s: intervalo entre verificações
- consecutive_failures: contador de falhas
- circuit_breaker_aberto_em: timestamp de bloqueio
- latency_media_ms: latência média das verificações
"""

from __future__ import annotations

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("mcp_hub", "0006_add_is_system_base_to_mcppreset"),
    ]

    operations = [
        migrations.AddField(
            model_name="mcpserverconnector",
            name="circuit_breaker_aberto_em",
            field=models.DateTimeField(
                blank=True,
                help_text="Quando preenchido, operacoes sao bloqueadas ate este horario.",
                null=True,
                verbose_name="Circuit breaker aberto em",
            ),
        ),
        migrations.AddField(
            model_name="mcpserverconnector",
            name="consecutive_failures",
            field=models.PositiveIntegerField(default=0, verbose_name="Falhas consecutivas"),
        ),
        migrations.AddField(
            model_name="mcpserverconnector",
            name="health_check_interval_s",
            field=models.PositiveIntegerField(
                default=300,
                help_text="Intervalo em segundos entre health checks automaticos.",
                verbose_name="Intervalo de health check (s)",
            ),
        ),
        migrations.AddField(
            model_name="mcpserverconnector",
            name="latencia_media_ms",
            field=models.PositiveIntegerField(
                default=0,
                help_text="Latencia media das ultimas verificacoes de saude.",
                verbose_name="Latencia media (ms)",
            ),
        ),
    ]
