# TRACE: 008-alta-coesao-baixo-acoplamento | Admin da app skills. | sha256:1f9d9a23
"""Admin da app skills."""

from django.contrib import admin

from skills.models import AgentSkill, Skill, SkillAuditEvent, SkillVersion


class AgentSkillInline(admin.TabularInline):
    model = AgentSkill
    extra = 0
    readonly_fields = ("created_at",)


class SkillVersionInline(admin.TabularInline):
    model = SkillVersion
    extra = 0
    readonly_fields = ("version_number", "skill_markdown", "created_at")


@admin.register(Skill)
class SkillAdmin(admin.ModelAdmin):
    list_display = ("nome", "tenant", "department", "categoria", "ativa", "created_at")
    list_filter = ("tenant", "categoria", "department")
    search_fields = ("nome", "descricao")
    inlines = [AgentSkillInline, SkillVersionInline]
    readonly_fields = ("created_at", "updated_at")

    def ativa(self, obj):
        return obj.agent_links.filter(ativa=True).exists()

    ativa.short_description = "Ativa"


@admin.register(AgentSkill)
class AgentSkillAdmin(admin.ModelAdmin):
    list_display = ("skill", "agent_template", "ativa", "is_primary", "created_at")
    list_filter = ("ativa", "is_primary")
    search_fields = ("skill__nome", "agent_template__name")


@admin.register(SkillVersion)
class SkillVersionAdmin(admin.ModelAdmin):
    list_display = ("skill", "version_number", "created_at")
    list_filter = ("skill",)


@admin.register(SkillAuditEvent)
class SkillAuditEventAdmin(admin.ModelAdmin):
    list_display = ("skill_id", "action", "employee", "created_at")
    list_filter = ("action",)
    search_fields = ("skill_id",)
    readonly_fields = (
        "skill_id",
        "action",
        "before_snapshot",
        "after_snapshot",
        "employee",
        "created_at",
    )
