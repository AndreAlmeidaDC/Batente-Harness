"""Views do app plugin."""

import json

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views import View
from django.views.generic import ListView, DetailView, FormView

from django.db import models

from plugin.models import Plugin, PluginComponent, PluginTenantConfig, PluginAuditLog
from plugin.services.plugin_registry import plugin_registry


class PluginListView(LoginRequiredMixin, ListView):
    """Lista todos os plugins instalados."""

    model = Plugin
    template_name = "plugin/plugin_list.html"
    context_object_name = "plugins"
    paginate_by = 20

    def get_queryset(self):
        queryset = Plugin.objects.all().order_by("name")

        # Busca por nome, autor ou descricao
        busca = self.request.GET.get("q", "").strip()
        if busca:
            queryset = queryset.filter(
                models.Q(name__icontains=busca)
                | models.Q(display_name__icontains=busca)
                | models.Q(author__icontains=busca)
                | models.Q(description__icontains=busca)
            )

        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["busca"] = self.request.GET.get("q", "")
        context["tipo_atual"] = self.request.GET.get("tipo", "")

        # Componentes descobertos (todos os componentes de plugins instalados)
        context["componentes_descobertos"] = PluginComponent.objects.filter(
            plugin__status__in=["INSTALLED", "ACTIVE"]
        ).select_related("plugin")

        return context


class PluginDetailView(LoginRequiredMixin, DetailView):
    """Detalhes de um plugin."""

    model = Plugin
    template_name = "plugin/plugin_detail.html"
    context_object_name = "plugin"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        plugin = self.get_object()
        context["components"] = plugin.components.all()
        context["tenant_configs"] = plugin.tenant_configs.all().select_related("tenant", "department")
        context["recent_audits"] = plugin.audit_logs.all()[:10]
        return context


class PluginInstallView(LoginRequiredMixin, View):
    """Instala um plugin a partir de um diretorio ou marketplace."""

    def post(self, request):
        plugin_input = request.POST.get("plugin_dir", "").strip()
        source = request.POST.get("source", "claude_code")

        if not plugin_input:
            messages.error(request, "Plugin não informado.")
            return redirect("plugin:plugin_list")

        # Detectar formato: name@source (marketplace) ou caminho local
        if "@" in plugin_input:
            # Formato marketplace: name@source
            success, message = plugin_registry.install_from_marketplace(plugin_input, source)
        else:
            # Formato diretorio local
            success, message = plugin_registry.install_plugin(plugin_input, source)

        if success:
            messages.success(request, message)
        else:
            messages.error(request, message)

        return redirect("plugin:plugin_list")


class PluginActivateView(LoginRequiredMixin, View):
    """Ativa um plugin para um tenant."""

    def post(self, request, pk):
        plugin = get_object_or_404(Plugin, pk=pk)

        # Obter tenant do usuario atual
        tenant_id = None
        if hasattr(request.user, "tenant_id") and request.user.tenant_id:
            tenant_id = request.user.tenant_id
        elif hasattr(request.user, "employee") and request.user.employee:
            # Employee tem department -> tenant
            employee = request.user.employee
            if hasattr(employee, "department") and employee.department:
                tenant_id = employee.department.tenant_id

        # Se nao encontrou no usuario, tentar buscar o primeiro tenant
        if not tenant_id:
            try:
                from multi_tenant.models import Tenant
                tenant = Tenant.objects.first()
                if tenant:
                    tenant_id = tenant.id
            except Exception:
                pass

        department_id = request.POST.get("department_id")

        if not tenant_id:
            messages.error(request, "Nenhum tenant encontrado. Configure seu perfil primeiro.")
            return redirect("plugin:plugin_detail", pk=pk)

        success, message = plugin_registry.activate_plugin(
            plugin.name,
            tenant_id,
            department_id,
        )

        if success:
            messages.success(request, message)
        else:
            messages.error(request, message)

        return redirect("plugin:plugin_detail", pk=pk)


class PluginDeactivateView(LoginRequiredMixin, View):
    """Desativa um plugin para um tenant."""

    def post(self, request, pk):
        plugin = get_object_or_404(Plugin, pk=pk)

        # Obter tenant do usuario atual
        tenant_id = None
        if hasattr(request.user, "tenant_id") and request.user.tenant_id:
            tenant_id = request.user.tenant_id
        elif hasattr(request.user, "employee") and request.user.employee:
            # Employee tem department -> tenant
            employee = request.user.employee
            if hasattr(employee, "department") and employee.department:
                tenant_id = employee.department.tenant_id

        # Se nao encontrou no usuario, tentar buscar o primeiro tenant
        if not tenant_id:
            try:
                from multi_tenant.models import Tenant
                tenant = Tenant.objects.first()
                if tenant:
                    tenant_id = tenant.id
            except Exception:
                pass

        department_id = request.POST.get("department_id")

        if not tenant_id:
            messages.error(request, "Nenhum tenant encontrado. Configure seu perfil primeiro.")
            return redirect("plugin:plugin_detail", pk=pk)

        success, message = plugin_registry.deactivate_plugin(
            plugin.name,
            tenant_id,
            department_id,
        )

        if success:
            messages.success(request, message)
        else:
            messages.error(request, message)

        return redirect("plugin:plugin_detail", pk=pk)


class PluginUninstallView(LoginRequiredMixin, View):
    """Desinstala um plugin."""

    def post(self, request, pk):
        plugin = get_object_or_404(Plugin, pk=pk)
        plugin_name = plugin.name

        success, message = plugin_registry.uninstall_plugin(plugin_name)

        if success:
            messages.success(request, message)
            return redirect("plugin:plugin_list")
        else:
            messages.error(request, message)
            return redirect("plugin:plugin_detail", pk=pk)


class PluginAuditListView(LoginRequiredMixin, ListView):
    """Lista logs de auditoria de plugins."""

    model = PluginAuditLog
    template_name = "plugin/plugin_audit_list.html"
    context_object_name = "audit_logs"
    paginate_by = 50

    def get_queryset(self):
        queryset = PluginAuditLog.objects.all()

        # Filtrar por plugin se informado
        plugin_id = self.request.GET.get("plugin")
        if plugin_id:
            queryset = queryset.filter(plugin_id=plugin_id)

        # Filtrar por ação se informada
        action = self.request.GET.get("action")
        if action:
            queryset = queryset.filter(action=action)

        return queryset.select_related("plugin", "tenant", "user")


# Views API para uso por plugins
class PluginSkillsAPIView(LoginRequiredMixin, View):
    """API que retorna skills de plugins ativos para o tenant atual."""

    def get(self, request):
        tenant_id = request.user.tenant_id if hasattr(request.user, "tenant_id") else None

        if not tenant_id:
            return JsonResponse({"error": "Tenant não identificado"}, status=400)

        skills = plugin_registry.get_plugin_skills(tenant_id)
        return JsonResponse({"skills": skills})