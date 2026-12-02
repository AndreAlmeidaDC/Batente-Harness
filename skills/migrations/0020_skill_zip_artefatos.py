# TRACE: 008-alta-coesao-baixo-acoplamento | Suporte a .zip e múltiplos artefatos em Skills. | sha256:00000020
"""Adiciona suporte a arquivos binários, metadados e estrutura completa de skills.

- SkillBundle: adiciona arquivo (FileField), tamanho_bytes e tipo 'data'/'binary'.
- Skill: adiciona versao, dependencias, autor, fonte_externa e checksum_sha256.
"""

from __future__ import annotations

import uuid

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("skills", "0004_agentcatalogentry_catalogcategory"),
    ]

    operations = [
        # ── SkillBundle: novos campos ─────────────────────────────────────
        migrations.AddField(
            model_name="skillbundle",
            name="arquivo",
            field=models.FileField(
                blank=True,
                help_text="Arquivo binário ou texto armazenado no storage.",
                null=True,
                upload_to="skills/%Y/%m/%d/",
                verbose_name="Arquivo",
            ),
        ),
        migrations.AddField(
            model_name="skillbundle",
            name="tamanho_bytes",
            field=models.PositiveIntegerField(default=0, verbose_name="Tamanho (bytes)"),
        ),
        migrations.AlterField(
            model_name="skillbundle",
            name="conteudo",
            field=models.TextField(blank=True, default="", verbose_name="Conteudo (texto)"),
        ),
        migrations.AlterField(
            model_name="skillbundle",
            name="file_type",
            field=models.CharField(
                choices=[
                    ("script", "Script"),
                    ("reference", "Referencia"),
                    ("template", "Template"),
                    ("config", "Configuracao"),
                    ("data", "Dados"),
                    ("binary", "Binario"),
                ],
                default="script",
                max_length=20,
                verbose_name="Tipo",
            ),
        ),
        # ── Skill: novos campos de metadados ──────────────────────────────
        migrations.AddField(
            model_name="skill",
            name="autor",
            field=models.CharField(blank=True, default="", max_length=200, verbose_name="Autor"),
        ),
        migrations.AddField(
            model_name="skill",
            name="checksum_sha256",
            field=models.CharField(
                blank=True,
                default="",
                help_text="Checksum do arquivo .zip original para verificação de integridade.",
                max_length=64,
                verbose_name="Checksum SHA-256",
            ),
        ),
        migrations.AddField(
            model_name="skill",
            name="dependencias",
            field=models.JSONField(
                blank=True,
                default=list,
                help_text="Lista de dependências Python (ex: ['pandas>=2.0', 'requests']).",
                verbose_name="Dependências (requirements)",
            ),
        ),
        migrations.AddField(
            model_name="skill",
            name="fonte_externa",
            field=models.URLField(blank=True, default="", verbose_name="Fonte externa (URL)"),
        ),
        migrations.AddField(
            model_name="skill",
            name="versao",
            field=models.CharField(default="1.0.0", max_length=20, verbose_name="Versão"),
        ),
    ]
