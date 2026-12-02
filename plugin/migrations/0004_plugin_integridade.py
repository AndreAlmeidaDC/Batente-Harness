# TRACE: 008-alta-coesao-baixo-acoplamento | Integridade e sandbox de plugins. | sha256:00000021
"""Adiciona campos de integridade, sandbox e segurança ao Plugin.

- checksum_sha256: verificação de integridade do .zip
- arquivo_zip: empacotamento padrão de mercado
- dependencias_python: requirements do plugin
- permissoes_exigidas: sandbox:execute, network:egress, fs:write, etc.
- classificacao_seguranca: baixo/medio/alto/critico
"""

from __future__ import annotations

import uuid

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("plugin", "0003_plugin_preset_activation"),
    ]

    operations = [
        migrations.AddField(
            model_name="plugin",
            name="arquivo_zip",
            field=models.FileField(
                blank=True,
                help_text="Pacote .zip do plugin (empacotamento padrão de mercado).",
                null=True,
                upload_to="plugins/%Y/%m/%d/",
                verbose_name="Arquivo .zip do plugin",
            ),
        ),
        migrations.AddField(
            model_name="plugin",
            name="checksum_sha256",
            field=models.CharField(
                blank=True,
                default="",
                help_text="Checksum do arquivo .zip do plugin para verificação de integridade.",
                max_length=64,
                verbose_name="Checksum SHA-256",
            ),
        ),
        migrations.AddField(
            model_name="plugin",
            name="classificacao_seguranca",
            field=models.CharField(
                choices=[
                    ("baixo", "Baixo"),
                    ("medio", "Medio"),
                    ("alto", "Alto"),
                    ("critico", "Critico"),
                ],
                default="medio",
                max_length=20,
                verbose_name="Classificacao de Seguranca",
            ),
        ),
        migrations.AddField(
            model_name="plugin",
            name="dependencias_python",
            field=models.JSONField(
                blank=True,
                default=list,
                help_text="Lista de dependencias (ex: ['pandas>=2.0', 'requests']).",
                verbose_name="Dependencias Python",
            ),
        ),
        migrations.AddField(
            model_name="plugin",
            name="permissoes_exigidas",
            field=models.JSONField(
                blank=True,
                default=list,
                help_text="['sandbox:execute', 'network:egress', 'fs:write']",
                verbose_name="Permissoes exigidas",
            ),
        ),
    ]
