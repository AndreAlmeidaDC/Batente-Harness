# TRACE: politica-ia | Sync painel→política: listas de skills/plugins e pendência de publicação. | sha256:pendente
"""Sincronização do painel com a Política de IA.

Adiciona listas de skills e plugins atribuídos no painel e a flag
``pendente_publicacao``, que sinaliza que o rascunho recebeu alterações
vindas do painel e precisa ser salvo/publicado para ter validade.
"""

from __future__ import annotations

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("interface_no_code", "0012_politicaia_validacao"),
    ]

    operations = [
        migrations.AddField(
            model_name="politicaia",
            name="skills_permitidas",
            field=models.TextField(
                blank=True,
                default="",
                help_text=(
                    "IDs das skills atribuídas a usuários ou agentes no painel, separados por vírgula. "
                    "Preenchido automaticamente ao atribuir no painel; exige publicação para valer."
                ),
                verbose_name="Skills permitidas (sincronizadas do painel)",
            ),
        ),
        migrations.AddField(
            model_name="politicaia",
            name="plugins_permitidos",
            field=models.TextField(
                blank=True,
                default="",
                help_text=(
                    "IDs das ativações de plugin atribuídas a agentes no painel, separados por vírgula. "
                    "Preenchido automaticamente ao atribuir/ativar no painel; exige publicação para valer."
                ),
                verbose_name="Plugins permitidos (sincronizados do painel)",
            ),
        ),
        migrations.AddField(
            model_name="politicaia",
            name="pendente_publicacao",
            field=models.BooleanField(
                default=False,
                help_text=(
                    "Marcado quando atribuições feitas no painel atualizam o rascunho. "
                    "Limpo ao publicar a política."
                ),
                verbose_name="Alterações do painel pendentes de publicação",
            ),
        ),
    ]
