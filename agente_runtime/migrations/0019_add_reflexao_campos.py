# TRACE: 008-alta-coesao-baixo-acoplamento | Adiciona campos de reflexão ao AgentTemplate (ReAct + reflexão). | sha256:00000019
"""Adiciona modo_reflexivo e max_ciclos_reflexao ao AgentTemplate.

Campos para o padrão ReAct + reflexão: antes de encerrar a sessão, o agente
auto-avalia a resposta final contra os requisitos do template e, se houver
violações e ainda restarem ciclos, pede auto-correção em vez de finalizar.
Isso permite lidar com tarefas complexas e longas.
"""

from __future__ import annotations

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("agente_runtime", "0018_add_aprovacao_expira_em"),
    ]

    operations = [
        migrations.AddField(
            model_name="agenttemplate",
            name="modo_reflexivo",
            field=models.BooleanField(
                default=False,
                help_text="Ativa auto-avaliação da resposta final antes de encerrar a sessão.",
                verbose_name="Auto-avaliação (reflexão)",
            ),
        ),
        migrations.AddField(
            model_name="agenttemplate",
            name="max_ciclos_reflexao",
            field=models.PositiveIntegerField(
                default=2,
                help_text="Máximo de ciclos de auto-correção por sessão (0 desativa).",
                verbose_name="Máximo de ciclos de reflexão",
            ),
        ),
    ]
