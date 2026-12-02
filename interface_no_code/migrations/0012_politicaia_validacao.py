# TRACE: 008-alta-coesao-baixo-acoplamento | Política de IA: campos de validação (validada_em / validada_por). | sha256:pendente
"""Adiciona campos de validação à Política de IA.

Permite que um responsável do tenant leia a política formatada (pop-up)
e a aprove, registrando quem e quando validou.
"""

from __future__ import annotations

from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("interface_no_code", "0011_politicaia_mcp"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name="politicaia",
            name="validada_em",
            field=models.DateTimeField(
                blank=True,
                help_text="Data e hora em que um responsável validou a política.",
                null=True,
                verbose_name="Validada em",
            ),
        ),
        migrations.AddField(
            model_name="politicaia",
            name="validada_por",
            field=models.ForeignKey(
                blank=True,
                help_text="Responsável que validou a política deste tenant.",
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="politicas_validadas",
                to=settings.AUTH_USER_MODEL,
                verbose_name="Validada por",
            ),
        ),
    ]
