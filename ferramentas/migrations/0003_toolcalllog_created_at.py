"""Adiciona created_at ao ToolCallLog para a linha do tempo da auditoria."""

import django.utils.timezone
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("ferramentas", "0002_mcpserverconnector_tenant"),
    ]

    operations = [
        migrations.AlterModelOptions(
            name="toolcalllog",
            options={"ordering": ["-created_at"], "verbose_name": "Chamada de ferramenta", "verbose_name_plural": "Chamadas de ferramenta"},
        ),
        migrations.AddField(
            model_name="toolcalllog",
            name="created_at",
            field=models.DateTimeField(
                auto_now_add=True,
                default=django.utils.timezone.now,
                editable=False,
                verbose_name="Criado em",
            ),
            preserve_default=False,
        ),
    ]