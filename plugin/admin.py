# TRACE: 008-alta-coesao-baixo-acoplamento | Admin do app plugin. | sha256:71277963
"""Admin do app plugin."""

from django.contrib import admin

from plugin.models import Plugin, PluginAuditLog, PluginComponent, PluginTenantConfig


@admin.register(Plugin)
class PluginAdmin(admin.ModelAdmin):
    list_display = ["name", "version", "status", "is_enabled", "installed_at"]
    list_filter = ["status", "is_enabled"]
    search_fields = ["name", "description"]
    readonly_fields = ["id", "installed_at", "updated_at", "activated_at"]

    def get_queryset(self, request):
        return super().get_queryset(request).order_by("name")


@admin.register(PluginComponent)
class PluginComponentAdmin(admin.ModelAdmin):
    list_display = ["plugin", "component_type", "name", "is_active"]
    list_filter = ["component_type", "is_active"]
    search_fields = ["name", "description"]
    raw_id_fields = ["plugin"]


@admin.register(PluginTenantConfig)
class PluginTenantConfigAdmin(admin.ModelAdmin):
    list_display = ["plugin", "tenant", "department", "is_active", "activated_at"]
    list_filter = ["is_active"]
    raw_id_fields = ["plugin", "tenant", "department", "activated_by"]
    readonly_fields = ["activated_at"]


@admin.register(PluginAuditLog)
class PluginAuditLogAdmin(admin.ModelAdmin):
    list_display = ["plugin", "action", "tenant", "user", "timestamp"]
    list_filter = ["action"]
    search_fields = ["plugin__name"]
    raw_id_fields = ["plugin", "tenant", "user"]
    readonly_fields = ["id", "timestamp"]
    date_hierarchy = "timestamp"

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("plugin", "tenant", "user")
