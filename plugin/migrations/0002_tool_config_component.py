"""Migration para adicionar tool_config e componente tool.

Revision ID: 0002
Revises: 0001
"""

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("plugin", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="plugincomponent",
            name="tool_config",
            field=models.JSONField(
                blank=True,
                default=dict,
                help_text=(
                    "Config da tool: {'module': 'plugins.foo.tools.bar', "
                    "'function': 'baz', 'schema': {...}}"
                ),
            ),
        ),
        migrations.AlterField(
            model_name="plugincomponent",
            name="component_type",
            field=models.CharField(
                choices=[
                    ("skill", "Skill"),
                    ("tool", "Tool"),
                    ("hook", "Hook"),
                    ("mcp_server", "MCP Server"),
                    ("agent", "Agent"),
                    ("command", "Command"),
                ],
                max_length=20,
            ),
        ),
    ]
