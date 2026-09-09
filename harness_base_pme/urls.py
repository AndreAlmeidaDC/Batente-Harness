"""Rotas raiz do projeto Harness Base PME."""

from django.contrib import admin, auth
from django.contrib.auth.views import LoginView
from django.shortcuts import redirect
from django.urls import include, path
from django.views.decorators.http import require_http_methods


@require_http_methods(["GET", "POST"])
def logout_view(request):
    """Logout seguro: aceita GET/POST para não quebrar links de UI e super admin."""
    auth.logout(request)
    return redirect("login")


urlpatterns = [
    path("admin/", admin.site.urls),
    path("login/", LoginView.as_view(template_name="interface_no_code/login.html"), name="login"),
    path("logout/", logout_view, name="logout"),
    path("mcp/", include("mcp_hub.urls")),
    path("a2a/", include("a2a_hub.urls")),
    path("plugins/", include("plugin.urls")),
    path("ferramentas/", include("ferramentas.urls")),
    path("auditoria/", include("auditoria.urls")),
    path("super-admin/", include("super_admin.urls")),
    path("", include("interface_no_code.urls")),
    path("skills/", include("skills.urls", namespace="skills")),
]