# TRACE: 008-alta-coesao-baixo-acoplamento | 10 | sha256:9c75b9a1
"""Converte gates_config em forma lista legada para o formato único dict.

Formato único (issue 10): ``{"gates": [ ... ]}`` — a lista de gates vive na
chave própria ``gates``; ``requirement``/``verificacao``/``max_turns``/
``budget_limit`` continuam como chaves próprias do mesmo dict.
"""

from django.db import migrations


def converter_listas_para_dict(apps, schema_editor):
    """Envolve listas legadas em ``{"gates": [...]}``."""
    AgentTemplate = apps.get_model("agente_runtime", "AgentTemplate")
    for template in AgentTemplate.objects.all().iterator():
        cfg = template.gates_config
        if isinstance(cfg, list):
            template.gates_config = {"gates": cfg}
            template.save(update_fields=["gates_config"])


def reverter_dict_para_lista(apps, schema_editor):
    """Desfaz apenas dicts com a chave única ``gates``."""
    AgentTemplate = apps.get_model("agente_runtime", "AgentTemplate")
    for template in AgentTemplate.objects.all().iterator():
        cfg = template.gates_config
        if isinstance(cfg, dict) and set(cfg) == {"gates"} and isinstance(cfg["gates"], list):
            template.gates_config = cfg["gates"]
            template.save(update_fields=["gates_config"])


class Migration(migrations.Migration):
    dependencies = [
        ("agente_runtime", "0016_add_subject_to_session"),
    ]

    operations = [
        migrations.RunPython(converter_listas_para_dict, reverter_dict_para_lista),
    ]
