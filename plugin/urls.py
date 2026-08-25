"""URLs do app plugin."""

from django.urls import path

from plugin import views

app_name = "plugin"

urlpatterns = [
    # Views principais
    path("", views.PluginListView.as_view(), name="plugin_list"),
    path("<uuid:pk>/", views.PluginDetailView.as_view(), name="plugin_detail"),
    path("install/", views.PluginInstallView.as_view(), name="plugin_install"),
    path("<uuid:pk>/activate/", views.PluginActivateView.as_view(), name="plugin_activate"),
    path("<uuid:pk>/deactivate/", views.PluginDeactivateView.as_view(), name="plugin_deactivate"),
    path("<uuid:pk>/uninstall/", views.PluginUninstallView.as_view(), name="plugin_uninstall"),
    # Auditoria
    path("audit/", views.PluginAuditListView.as_view(), name="plugin_audit_list"),
    # API
    path("api/skills/", views.PluginSkillsAPIView.as_view(), name="plugin_skills_api"),
]