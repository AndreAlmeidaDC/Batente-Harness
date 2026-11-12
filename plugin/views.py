# TRACE: 008-alta-coesao-baixo-acoplamento | Views da biblioteca de plugins — marketplace de plugins. | sha256:856d7e52
"""Views da biblioteca de plugins — marketplace de plugins."""

from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from interface_no_code.permissoes_ui import (
    departamento_do,
    employee_atual,
    requerir_supervisor,
)
from multi_tenant.models import Department

from .models import Plugin, PluginActivation, PluginActivationLog, PluginPreset
from .services.plugin_loader import PluginToolLoader


# ── Busca e segmentação ────────────────────────────────────────────────

SEGMENTOS = {
    "dados": "Análise de Dados",
    "produtividade": "Produtividade",
    "comunicacao": "Comunicação",
    "financeiro": "Financeiro",
    "vendas": "Vendas",
    "marketing": "Marketing",
    "rh": "RH",
    "juridico": "Jurídico",
    "fiscal": "Fiscal (BR)",
    "tecnologia": "Tecnologia",
    "outros": "Outros",
}

CategoriaSegmento = {
    "dados": "dados",
    "produtividade": "produtividade",
    "comunicacao": "comunicacao",
    "financeiro": "financeiro",
    "vendas": "vendas",
    "marketing": "marketing",
    "rh": "rh",
    "juridico": "juridico",
    "fiscal": "fiscal",
    "tecnologia": "tecnologia",
    "outros": "outros",
}


def _construir_q_busca(busca):
    """Monta Q para busca textual."""
    return (
        Q(nome__icontains=busca)
        | Q(descricao__icontains=busca)
        | Q(categoria__icontains=busca)
        | Q(tools__contains=[busca])
        | Q(skills__contains=[busca])
    )


# ── Views principais ───────────────────────────────────────────────────


@requerir_supervisor
def plugin_lista(request):
    """Lista de plugins do departamento + presets disponíveis."""
    depto = departamento_do(request)
    busca = request.GET.get("q", "").strip()
    segmento_filter = request.GET.get("segmento", "").strip()
    page_num = request.GET.get("page", 1)

    # Plugins ativos neste departamento
    ativos = PluginActivation.objects.filter(department=depto, is_active=True).select_related(
        "preset_origin", "plugin"
    )

    # Presets disponíveis
    presets = PluginPreset.objects.filter(is_active=True)

    # Busca
    if busca:
        presets = presets.filter(_construir_q_busca(busca))

    # Filtro por segmento
    if segmento_filter and segmento_filter in SEGMENTOS:
        categorias_segmento = [
            cat for cat, seg in CategoriaSegmento.items() if seg == segmento_filter
        ]
        presets = presets.filter(categoria__in=categorias_segmento)

    # Marca quais já estão instalados
    instalados = set(
        ativos.filter(preset_origin__isnull=False).values_list("preset_origin__slug", flat=True)
    )

    presets_com_segmento = []
    for preset in presets:
        seg_key = CategoriaSegmento.get(preset.categoria, "outros")
        seg_label = SEGMENTOS.get(seg_key, seg_key.title())
        presets_com_segmento.append(
            {
                "preset": preset,
                "segmento_key": seg_key,
                "segmento_label": seg_label,
                "instalado": preset.slug in instalados,
            }
        )

    paginator = Paginator(presets_com_segmento, 12)
    page_obj = paginator.get_page(page_num)

    return render(
        request,
        "plugin/plugin_lista.html",
        {
            "ativos": ativos,
            "itens": page_obj,
            "instalados": instalados,
            "departamento": depto,
            "busca": busca,
            "segmentos": SEGMENTOS,
            "segmento_atual": segmento_filter,
            "total": presets.count(),
        },
    )


@requerir_supervisor
def plugin_ativar(request, preset_id):
    """Ativa um plugin do preset. Se tiver config_fields, mostra formulário."""
    depto = departamento_do(request)
    preset = get_object_or_404(PluginPreset, pk=preset_id)

    # Verifica se já está ativado
    if PluginActivation.objects.filter(
        department=depto, preset_origin=preset, is_active=True
    ).exists():
        messages.warning(
            request,
            f"O plugin '{preset.nome}' já está ativo neste departamento.",
        )
        return redirect("plugin:plugin_lista")

    # Se não tem config_fields, ativa direto
    config_fields = preset.config_fields or []
    if not config_fields:
        activation = PluginActivation.objects.create(
            tenant=depto.tenant,
            department=depto,
            name=preset.nome,
            preset_origin=preset,
            is_active=True,
        )

        # Registra log
        emp = employee_atual(request)
        PluginActivationLog.objects.create(
            employee=emp,
            preset=preset,
            activation_id=activation.id,
            metodo="wizard",
        )

        # Atualiza contador
        preset.downloads += 1
        preset.save(update_fields=["downloads"])

        messages.success(
            request,
            f"Plugin '{preset.nome}' ativado com sucesso.",
        )
        return redirect("plugin:plugin_lista")

    # Se tem config_fields, mostra formulário dinâmico
    return render(
        request,
        "plugin/plugin_ativar.html",
        {
            "preset": preset,
            "config_fields": config_fields,
            "departamento": depto,
        },
    )


@requerir_supervisor
def plugin_ativar_submit(request, preset_id):
    """Processa ativação com config_fields."""
    depto = departamento_do(request)
    preset = get_object_or_404(PluginPreset, pk=preset_id)

    if request.method != "POST":
        return redirect("plugin:plugin_ativar", preset_id=preset_id)

    # Coleta config do usuário
    user_config = {}
    for field in preset.config_fields or []:
        name = field["name"]
        value = request.POST.get(name, "")
        if field.get("required") and not value:
            messages.error(request, f"O campo '{field.get('label', name)}' é obrigatório.")
            return redirect("plugin:plugin_ativar", preset_id=preset_id)
        user_config[name] = value

    # Cria ativação
    activation = PluginActivation.objects.create(
        tenant=depto.tenant,
        department=depto,
        name=preset.nome,
        preset_origin=preset,
        user_config=user_config,
        is_active=True,
    )

    # Registra log
    emp = employee_atual(request)
    PluginActivationLog.objects.create(
        employee=emp,
        preset=preset,
        activation_id=activation.id,
        metodo="wizard",
    )

    # Atualiza contador
    preset.downloads += 1
    preset.save(update_fields=["downloads"])

    messages.success(
        request,
        f"Plugin '{preset.nome}' ativado com sucesso.",
    )
    return redirect("plugin:plugin_lista")


@requerir_supervisor
def plugin_detalhe(request, activation_id):
    """Detalhes de uma ativação de plugin."""
    depto = departamento_do(request)
    activation = get_object_or_404(
        PluginActivation,
        pk=activation_id,
        department=depto,
    )

    # Tools do plugin (se disponível)
    tools = []
    if activation.plugin:
        loader = PluginToolLoader()
        tools = loader.load_tools_from_plugin(activation.plugin)

    return render(
        request,
        "plugin/plugin_detalhe.html",
        {
            "activation": activation,
            "preset": activation.preset_origin,
            "tools": tools,
            "departamento": depto,
        },
    )


@requerir_supervisor
@require_POST
def plugin_toggle(request, activation_id):
    """Ativa/desativa uma ativação de plugin."""
    depto = departamento_do(request)
    activation = get_object_or_404(
        PluginActivation,
        pk=activation_id,
        department=depto,
    )
    activation.is_active = not activation.is_active
    activation.status = "active" if activation.is_active else "inactive"
    activation.save(update_fields=["is_active", "status"])

    status_msg = "ativado" if activation.is_active else "desativado"
    messages.success(request, f"Plugin '{activation.name}' {status_msg}.")
    return redirect("plugin:plugin_detalhe", activation_id=activation_id)


@requerir_supervisor
@require_POST
def plugin_desativar(request, activation_id):
    """Remove uma ativação de plugin (desinstala)."""
    depto = departamento_do(request)
    activation = get_object_or_404(
        PluginActivation,
        pk=activation_id,
        department=depto,
    )
    nome = activation.name
    activation.delete()
    messages.success(request, f"Plugin '{nome}' removido com sucesso.")
    return redirect("plugin:plugin_lista")


@requerir_supervisor
def plugin_detalhe_preset(request, preset_id):
    """Detalhes de um preset (sem ativar)."""
    preset = get_object_or_404(PluginPreset, pk=preset_id)
    depto = departamento_do(request)

    # Verifica se já está ativado
    ja_ativado = PluginActivation.objects.filter(
        department=depto, preset_origin=preset, is_active=True
    ).exists()

    return render(
        request,
        "plugin/plugin_detalhe_preset.html",
        {
            "preset": preset,
            "ja_ativado": ja_ativado,
            "departamento": depto,
        },
    )
