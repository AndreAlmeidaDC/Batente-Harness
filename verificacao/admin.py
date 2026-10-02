"""Admin do app verificacao."""

from django.contrib import admin

from .models import VerificationResult


@admin.register(VerificationResult)
class VerificationResultAdmin(admin.ModelAdmin):
    """Administração de resultados de verificação."""

    list_display = ("session", "turn", "artifact_type", "status", "correction_cycles")
