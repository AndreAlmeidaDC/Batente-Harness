"""View de configuracoes consolidadas do tenant."""

from django.conf import settings
from django.contrib import messages
from django.shortcuts import redirect, render

from billing_byok.models import TenantByokConfig, TenantModelConfig
from mcp_hub.models import McpServerConnector
from ferramentas.models import RestToolConfig
from interface_no_code.permissoes_ui import requerir_supervisor, tenant_do
from multi_tenant.models import Department, Tenant


@requerir_supervisor
def configuracoes(request):
    """Pagina consolidada de configuracoes do tenant."""
    tenant = tenant_do(request)

    byok = TenantByokConfig.objects.filter(tenant=tenant).first()
    llm_configs = TenantModelConfig.objects.filter(tenant=tenant).order_by("-is_active", "-created_at")
    departamentos = Department.objects.filter(tenant=tenant)
    ferramentas = McpServerConnector.objects.filter(tenant=tenant)
    rest_tools = RestToolConfig.objects.filter(tenant=tenant)

    tenant_default_model = llm_configs.filter(is_active=True).first()

    provider = (
        tenant_default_model.provider
        if tenant_default_model
        else getattr(settings, "HARNESS_DEFAULT_PROVIDER", "openai")
    )
    modelo = (
        tenant_default_model.model_name
        if tenant_default_model
        else getattr(settings, "HARNESS_DEFAULT_MODEL", "gpt-4o-mini")
    )

    return render(request, "interface_no_code/configuracoes.html", {
        "tenant": tenant,
        "byok": byok,
        "llm_configs": llm_configs,
        "departamentos": departamentos,
        "ferramentas": ferramentas,
        "rest_tools": rest_tools,
        "provider": provider,
        "modelo": modelo,
        "tenant_default_model": tenant_default_model,
    })


@requerir_supervisor
def configuracoes_byok(request):
    """Edicao da configuracao BYOK."""
    tenant = tenant_do(request)
    config = TenantByokConfig.objects.filter(tenant=tenant).first()

    if request.method == "POST" and config:
        config.byok_api_key_vault_ref = request.POST.get("byok_api_key", config.byok_api_key_vault_ref)
        config.platform_api_key_vault_ref = request.POST.get("platform_api_key", config.platform_api_key_vault_ref)
        config.byok_model_name = request.POST.get("byok_model_name", config.byok_model_name)
        config.save()
        messages.success(request, "Configuracao LLM atualizada.")
        return redirect("interface_no_code:configuracoes")

    return render(request, "interface_no_code/config_byok.html", {"config": config})


@requerir_supervisor
def configuracoes_departamento(request, dept_id=None):
    """Edicao de departamento."""
    tenant = tenant_do(request)
    dept = Department.objects.filter(tenant=tenant, pk=dept_id).first() if dept_id else None

    if request.method == "POST":
        nome = request.POST.get("nome", "").strip()
        if dept:
            dept.name = nome
            dept.save()
            messages.success(request, f"Departamento '{nome}' atualizado.")
        else:
            Department.objects.create(tenant=tenant, name=nome)
            messages.success(request, f"Departamento '{nome}' criado.")
        return redirect("interface_no_code:configuracoes")

    return render(request, "interface_no_code/config_departamento.html", {"dept": dept})
