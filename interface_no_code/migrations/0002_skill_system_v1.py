"""Sistema de Skills Reutilizáveis — migração manual.

Como a tabela AgentSkill antiga tem 0 linhas, removemos e recriamos
com o novo schema de pivot, sem necessidade de data migration.
"""

import django.db.models.deletion
import django.utils.timezone
import uuid
from django.db import migrations, models


def forwards(apps, schema_editor):
    """Nada a fazer — AgentSkill antiga está vazia."""
    pass


def backwards(apps, schema_editor):
    """Reverte para o schema antigo (0001)."""
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("interface_no_code", "0001_initial"),
        ("multi_tenant", "0001_initial"),
        ("agente_runtime", "0008_alter_agendamento_options_remove_agendamento_crontab_and_more"),
    ]

    operations = [
        # ── FASE 1: remover AgentSkill antigo (0 rows) ───────────────
        migrations.DeleteModel(name="AgentSkill"),

        # ── FASE 2: criar Skill (catálogo) ───────────────────────────
        migrations.CreateModel(
            name="Skill",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("nome", models.CharField(max_length=200, verbose_name="Nome da skill")),
                ("descricao", models.TextField(blank=True, verbose_name="Descrição")),
                ("categoria", models.CharField(
                    choices=[
                        ("comunicacao", "Comunicação"),
                        ("dados", "Dados"),
                        ("office", "Office"),
                        ("gestao", "Gestão"),
                        ("custom", "Custom"),
                    ],
                    default="custom",
                    max_length=50,
                    verbose_name="Categoria",
                )),
                ("skill_markdown", models.TextField(
                    help_text="Conteúdo completo no formato Anthropic (frontmatter + markdown)",
                    verbose_name="SKILL.md",
                )),
                ("tags", models.JSONField(blank=True, default=list, verbose_name="Tags")),
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="Criado em")),
                ("updated_at", models.DateTimeField(auto_now=True, verbose_name="Atualizado em")),
                ("criado_por", models.ForeignKey(
                    blank=True,
                    null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name="skills_criadas",
                    to="multi_tenant.employee",
                    verbose_name="Criado por",
                )),
                ("department", models.ForeignKey(
                    blank=True,
                    help_text="Null = escopo empresa (visível para todos)",
                    null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name="skills",
                    to="multi_tenant.department",
                    verbose_name="Departamento",
                )),
                ("tenant", models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name="skills",
                    to="multi_tenant.tenant",
                    verbose_name="Tenant",
                )),
            ],
            options={
                "verbose_name": "Skill",
                "verbose_name_plural": "Skills",
            },
        ),

        # ── FASE 3: criar AgentSkill (novo pivot) ────────────────────
        migrations.CreateModel(
            name="AgentSkill",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("ativa", models.BooleanField(default=True, verbose_name="Ativa")),
                ("is_primary", models.BooleanField(
                    default=False,
                    help_text="Define persona e blueprint do agente",
                    verbose_name="Primária",
                )),
                ("created_at", models.DateTimeField(default=django.utils.timezone.now, verbose_name="Criado em")),
                ("agent_template", models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name="skill_links",
                    to="agente_runtime.agenttemplate",
                    verbose_name="Agente",
                )),
                ("skill", models.ForeignKey(
                    on_delete=django.db.models.deletion.PROTECT,
                    related_name="agent_links",
                    to="interface_no_code.skill",
                    verbose_name="Skill",
                )),
            ],
            options={
                "verbose_name": "Vínculo agente-skill",
                "verbose_name_plural": "Vínculos agente-skill",
            },
        ),

        # ── FASE 4: criar SkillVersion ───────────────────────────────
        migrations.CreateModel(
            name="SkillVersion",
            fields=[
                ("id", models.BigAutoField(primary_key=True, serialize=False)),
                ("version_number", models.PositiveIntegerField(verbose_name="Número da versão")),
                ("skill_markdown", models.TextField(verbose_name="SKILL.md snapshot")),
                ("gates_snapshot", models.JSONField(blank=True, default=list, verbose_name="Gates snapshot")),
                ("compiled_spec", models.JSONField(blank=True, default=dict, verbose_name="AgentSpec compilado")),
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="Criado em")),
                ("criado_por", models.ForeignKey(
                    blank=True,
                    null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name="skill_versions",
                    to="multi_tenant.employee",
                    verbose_name="Criado por",
                )),
                ("skill", models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name="versions",
                    to="interface_no_code.skill",
                    verbose_name="Skill",
                )),
            ],
            options={
                "verbose_name": "Versão da skill",
                "verbose_name_plural": "Versões da skill",
            },
        ),

        # ── FASE 5: criar SkillAuditEvent ────────────────────────────
        migrations.CreateModel(
            name="SkillAuditEvent",
            fields=[
                ("id", models.BigAutoField(primary_key=True, serialize=False)),
                ("skill_id", models.UUIDField(verbose_name="Skill ID")),
                ("agent_template_id", models.UUIDField(blank=True, null=True, verbose_name="Agente ID")),
                ("action", models.CharField(
                    choices=[
                        ("skill_criada", "Criação"),
                        ("skill_atualizada", "Atualização"),
                        ("skill_deletada", "Exclusão"),
                        ("skill_linkada", "Vínculo a agente"),
                        ("skill_deslinkada", "Desvínculo"),
                        ("skill_compilada", "Compilação"),
                        ("skill_ativa_toggle", "Toggle ativa"),
                        ("skill_primaria_toggle", "Toggle primária"),
                        ("skill_importada", "Importação"),
                        ("skill_exportada", "Exportação"),
                        ("skill_rollback", "Rollback versão"),
                    ],
                    max_length=30,
                    verbose_name="Ação",
                )),
                ("before_snapshot", models.JSONField(blank=True, default=dict, verbose_name="Snapshot antes")),
                ("after_snapshot", models.JSONField(blank=True, default=dict, verbose_name="Snapshot depois")),
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="Criado em")),
                ("employee", models.ForeignKey(
                    blank=True,
                    null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_name="skill_audit_events",
                    to="multi_tenant.employee",
                    verbose_name="Funcionário",
                )),
            ],
            options={
                "verbose_name": "Evento de auditoria de skill",
                "verbose_name_plural": "Eventos de auditoria de skills",
            },
        ),

        # ── FASE 6: constraints + índices ────────────────────────────
        migrations.AddConstraint(
            model_name="skill",
            constraint=models.UniqueConstraint(
                fields=("tenant", "nome"),
                name="unique_skill_name_per_tenant",
            ),
        ),
        migrations.AddIndex(
            model_name="skillversion",
            index=models.Index(fields=["skill", "version_number"], name="skillversion_skill_ver_idx"),
        ),
        migrations.AddConstraint(
            model_name="skillversion",
            constraint=models.UniqueConstraint(
                fields=("skill", "version_number"),
                name="unique_skill_version",
            ),
        ),
        migrations.AddIndex(
            model_name="skillauditevent",
            index=models.Index(fields=["skill_id", "action"], name="skillaudit_skill_act_idx"),
        ),
        migrations.AddIndex(
            model_name="skillauditevent",
            index=models.Index(fields=["created_at"], name="skillaudit_created_idx"),
        ),
        migrations.AddConstraint(
            model_name="agentskill",
            constraint=models.UniqueConstraint(
                fields=("agent_template", "skill"),
                name="unique_agent_skill_link",
            ),
        ),
        migrations.AddConstraint(
            model_name="agentskill",
            constraint=models.UniqueConstraint(
                fields=("agent_template",),
                condition=models.Q(is_primary=True),
                name="unique_primary_per_agent",
            ),
        ),

    ]
