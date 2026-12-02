# TRACE: 008-alta-coesao-baixo-acoplamento | Admin do app multi_tenant. | sha256:9f789338
"""Admin do app multi_tenant."""

from django.contrib import admin

from .models import Department, Employee, GovernanceLevel, Tenant


@admin.register(Tenant)
class TenantAdmin(admin.ModelAdmin):
    """Administração de tenants."""

    list_display = ("name", "active_plan_status", "created_at")
    list_filter = ("active_plan_status",)


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    """Administração de departamentos."""

    list_display = ("name", "tenant", "kind", "matriz")
    list_filter = ("tenant", "kind")


@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    """Administração de funcionários."""

    list_display = ("user", "department", "is_department_admin")
    list_filter = ("is_department_admin",)


@admin.register(GovernanceLevel)
class GovernanceLevelAdmin(admin.ModelAdmin):
    """Administração de níveis de governança."""

    list_display = ("name", "tenant")
