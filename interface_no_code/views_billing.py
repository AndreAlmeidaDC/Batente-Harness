# TRACE: 008-alta-coesao-baixo-acoplamento | Views de billing, motor LLM e BYOK (Super Admin do tenant). | sha256:dca8979f
"""Views de billing, motor LLM e BYOK (Super Admin do tenant)."""

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render

from billing_byok.models import BillingPlan, Invoice, TenantByokConfig, TenantModelConfig
from billing_byok.services.vault import VaultIndisponivel
from interface_no_code.forms import ByokForm, ModeloLLMForm
from interface_no_code.permissoes_ui import requerir_tenant_admin, tenant_do


@requerir_tenant_admin
def llm_configs(request):
    """Lista de modelos LLM configurados para o motor."""
    tenant = tenant_do(request)
    modelos = TenantModelConfig.objects.filter(tenant=tenant).order_by("-is_active", "-created_at")
    return render(
        request,
        "interface_no_code/billing/llm_configs.html",
        {"modelos": modelos, "tenant": tenant},
    )


@requerir_tenant_admin
def llm_config_form(request, config_id=None):
    """Cria ou edita um modelo LLM do motor (com chave opcional via Vault)."""
    tenant = tenant_do(request)
    config = None
    if config_id:
        config = get_object_or_404(TenantModelConfig, pk=config_id, tenant=tenant)

    form = ModeloLLMForm(request.POST or None, instance=config, tenant=tenant)
    if request.method == "POST" and form.is_valid():
        try:
            form.save()
        except VaultIndisponivel as exc:
            messages.error(
                request,
                f"Não foi possível salvar a chave no Vault: {exc}. "
                "Verifique VAULT_MODE, VAULT_ADDR e VAULT_TOKEN no .env.",
            )
            return render(
                request,
                "interface_no_code/billing/llm_config_form.html",
                {"form": form, "config": config, "tenant": tenant},
            )
        acao = "atualizado" if config else "criado"
        messages.success(request, f"Modelo LLM {acao} com sucesso.")
        return redirect("interface_no_code:llm_configs")

    return render(
        request,
        "interface_no_code/billing/llm_config_form.html",
        {"form": form, "config": config, "tenant": tenant},
    )


@requerir_tenant_admin
def byok(request):
    """Painel BYOK editável (chave, provedor, modelo).

    O plano é sempre o único plano open-source (ilimitado). Ao criar a
    configuração pela primeira vez, já associa o plano open-source e
    orçamento ilimitado (max_monthly_budget = None).
    """
    tenant = tenant_do(request)
    from billing_byok.services.planos import plano_gratuito

    config, _criado = TenantByokConfig.objects.get_or_create(
        tenant=tenant,
        defaults={
            "plan": plano_gratuito(),
            "max_monthly_budget": None,
        },
    )
    # Garante plano e orçamento ilimitado mesmo em registros existentes.
    if config.plan_id is None or config.plan.name != "open-source":
        config.plan = plano_gratuito()
        config.max_monthly_budget = None
        config.save(update_fields=["plan", "max_monthly_budget"])

    if request.method == "POST":
        acao = request.POST.get("acao")

        if acao == "remover":
            return _remover_chave(request, config)

        if acao == "testar":
            return _testar_conexao(request, config)

        form = ByokForm(request.POST or None, instance=config)
        if form.is_valid():
            try:
                form.save()
            except VaultIndisponivel as exc:
                messages.error(
                    request,
                    f"Não foi possível salvar a chave no Vault: {exc}. "
                    "Verifique VAULT_MODE, VAULT_ADDR e VAULT_TOKEN no .env.",
                )
                return render(
                    request,
                    "interface_no_code/billing/byok.html",
                    {"form": form, "config": config, "tenant": tenant},
                )
            messages.success(request, "Configuração BYOK atualizada.")
            return redirect("interface_no_code:byok")
        return render(
            request,
            "interface_no_code/billing/byok.html",
            {"form": form, "config": config, "tenant": tenant},
        )

    form = ByokForm(instance=config)
    return render(
        request,
        "interface_no_code/billing/byok.html",
        {"form": form, "config": config, "tenant": tenant},
    )


def _testar_conexao(request, config):
    """Chama o provedor ativo com uma mensagem mínima e reporta o resultado."""
    from billing_byok.services.roteador import (
        ChaveInvalida,
        RateLimit,
        RoteadorLLM,
        RoteamentoError,
    )

    if not config.byok_enabled or not config.byok_api_key_vault_ref:
        messages.error(request, "Habilite o BYOK e informe a chave antes de testar.")
        return redirect("interface_no_code:byok")

    roteador = RoteadorLLM()
    try:
        resposta = roteador.chamar(
            str(config.tenant_id),
            [{"role": "user", "content": "Responda apenas: OK"}],
            max_tokens=8,
        )
    except ChaveInvalida as exc:
        messages.error(request, f"Falha na conexão: {exc}")
    except RateLimit as exc:
        messages.error(request, f"Falha na conexão: {exc}")
    except RoteamentoError as exc:
        messages.error(request, f"Falha na conexão: {exc}")
    else:
        uso = resposta.get("usage", {})
        messages.success(
            request,
            "Conexão OK com {} ({} tokens).".format(
                config.byok_model_name or config.byok_provider,
                uso.get("total_tokens", 0),
            ),
        )
    return redirect("interface_no_code:byok")


def _remover_chave(request, config):
    """Revoga a chave BYOK no Vault e limpa a referência no modelo."""
    from billing_byok.services.vault import obter_adaptador_vault

    if not config.byok_api_key_vault_ref:
        messages.warning(request, "Não há chave BYOK configurada para remover.")
        return redirect("interface_no_code:byok")

    try:
        obter_adaptador_vault().revoke_secret(config.byok_api_key_vault_ref)
    except Exception as exc:  # noqa: BLE001
        messages.error(request, f"Não foi possível remover a chave: {exc}")
        return redirect("interface_no_code:byok")

    config.byok_api_key_vault_ref = ""
    config.save(update_fields=["byok_api_key_vault_ref"])
    messages.success(request, "Chave BYOK removida do Vault.")
    return redirect("interface_no_code:byok")


@requerir_tenant_admin
def planos(request):
    """Catálogo de planos (leitura) e plano assinado pelo tenant."""
    tenant = tenant_do(request)
    config, _ = TenantByokConfig.objects.get_or_create(
        tenant=tenant,
        defaults={
            "plan": BillingPlan.objects.first(),
        },
    )
    return render(
        request,
        "interface_no_code/billing/planos.html",
        {
            "planos": BillingPlan.objects.all(),
            "config": config,
            "tenant": tenant,
        },
    )


@requerir_tenant_admin
def faturas(request):
    """Lista de faturas do tenant."""
    tenant = tenant_do(request)
    lista = Invoice.objects.filter(tenant=tenant).order_by("-billing_period_start")
    return render(
        request, "interface_no_code/billing/faturas.html", {"faturas": lista, "tenant": tenant}
    )


@requerir_tenant_admin
def fatura_detalhe(request, fatura_id):
    """Detalhe de uma fatura."""
    tenant = tenant_do(request)
    fatura = get_object_or_404(Invoice, pk=fatura_id, tenant=tenant)
    return render(request, "interface_no_code/billing/fatura_detalhe.html", {"fatura": fatura})
