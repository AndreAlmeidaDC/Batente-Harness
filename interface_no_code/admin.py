# TRACE: 008-alta-coesao-baixo-acoplamento | Admin do app interface_no_code. | sha256:0eaff400
"""Admin do app interface_no_code."""

from django.contrib import admin

from .models import ApprovalRequest


@admin.register(ApprovalRequest)
class ApprovalRequestAdmin(admin.ModelAdmin):
    """Administração de pedidos de aprovação."""

    list_display = ("action_description", "session", "employee", "status")
    list_filter = ("status",)
