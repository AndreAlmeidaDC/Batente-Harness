# TRACE: 008-alta-coesao-baixo-acoplamento | Política de IA: divisão de MCPs (conectores externos). | sha256:pendente
"""Adiciona campos de MCP à Política de IA por tenant.

Os novos campos permitem ao administrador do tenant habilitar conexões MCP,
definir categorias permitidas e listar presets globais aprovados/proibidos,
segundo o princípio de menor privilégio (fail-closed).
"""

from __future__ import annotations

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("interface_no_code", "0010_politicaia_cargo_politicaia_email_empresa_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="politicaia",
            name="mcp_categorias_permitidas",
            field=models.TextField(
                blank=True,
                default="",
                help_text="Categorias separadas por vírgula: email, docs, messaging, gestao, code, financeiro, crm, busca, dados, infra, monitor, fiscal, juridico, agro, outros. Vazio = nenhuma categoria é liberada (fail-closed).",
                verbose_name="Categorias de MCP permitidas",
            ),
        ),
        migrations.AddField(
            model_name="politicaia",
            name="mcp_habilitado",
            field=models.BooleanField(
                default=False,
                help_text="Permitir que agentes se conectem a servidores MCP externos.",
                verbose_name="Conexões MCP habilitadas",
            ),
        ),
        migrations.AddField(
            model_name="politicaia",
            name="mcp_presets_permitidos",
            field=models.TextField(
                blank=True,
                default="",
                help_text="IDs dos presets MCP globais que este tenant pode ativar, separados por vírgula. Vazio = nenhum MCP é liberado (fail-closed).",
                verbose_name="Presets MCP permitidos",
            ),
        ),
        migrations.AddField(
            model_name="politicaia",
            name="mcp_presets_proibidos",
            field=models.TextField(
                blank=True,
                default="",
                help_text="IDs dos presets MCP expressamente proibidos. Prevale sobre a permissão de presets permitidos.",
                verbose_name="Presets MCP proibidos",
            ),
        ),
    ]
