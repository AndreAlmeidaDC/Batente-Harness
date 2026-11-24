# TRACE: 008-alta-coesao-baixo-acoplamento | Views da biblioteca de plugins — marketplace de plugins. | sha256:98664ccf
# TRACE: 008-alta-coesao-baixo-acoplamento | Views da biblioteca de plugins — marketplace de plugins. | sha256:placeholder
"""Views da biblioteca de plugins — marketplace de plugins."""

from __future__ import annotations

import io
import logging
import zipfile

from django.contrib import messages
from django.core.files.base import ContentFile
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from interface_no_code.permissoes_ui import (
    departamento_do,
    employee_atual,
    requerir_supervisor,
)

from .models import Plugin, PluginActivation, PluginActivationLog, PluginPreset
from .services.manifest_validator import extrair_manifest_de_zip
from .services.plugin_loader import PluginToolLoader
from .services.plugin_registry import plugin_registry

logger = logging.getLogger(__name__)


def _sync_politica_plugin(request, tenant, *, activation_ids=()):
    """Sincroniza plugins (ativações) com o rascunho da Política de IA (best-effort)."""
    try:
        from interface_no_code.services.politica_sync import (
            AVISO_PENDENTE_PUBLICACAO,
            sincronizar_rascunho,
        )

        ids = [str(i) for i in activation_ids if i]
        _rascunho, alterou = sincronizar_rascunho(
            tenant,
            plugins_ids=ids,
            plugins_habilitar=bool(ids),
        )
    except Exception:
        logger.exception(
            "Falha ao sincronizar plugin com a Política de IA (tenant=%s)",
            getattr(tenant, "id", None),
        )
        return
    if alterou:
        messages.warning(request, AVISO_PENDENTE_PUBLICACAO)


# ── Guardrails da Política de IA ───────────────────────────────────────


def _classificacao_do_preset(preset: PluginPreset) -> str:
    """Risco do preset para a política: base do sistema = baixo; demais = médio.

    Presets não carregam classificação própria; a curadoria da plataforma
    (`is_system_base`) é o indício de risco disponível no modelo.
    """
    return "baixo" if preset.is_system_base else "medio"


def _bloqueio_politica_plugin(
    tenant,
    classificacao: str,
    permissoes: list[str] | None = None,
    tem_checksum: bool = False,
) -> str | None:
    """Retorna o motivo de bloqueio da Política de IA ou None (permitido).

    Fail-closed: sem política ativa com plugins habilitados, ativação e
    importação são bloqueadas. Import local evita ciclo views ↔ grafo.
    """
    if tenant is None:
        # Contexto de plataforma (superuser sem departamento): não há
        # política de tenant a aplicar.
        return None

    from agente_runtime.grafo.politica_guardrails import (
        carregar_politica_tenant,
        verificar_plugin,
    )

    estado = {"politica_ia": carregar_politica_tenant(tenant.id)}
    ok, motivo = verificar_plugin(estado, classificacao, list(permissoes or []), tem_checksum)
    return None if ok else motivo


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

    # Guardrail da Política de IA (fail-closed): preset não instala pacote
    # externo, então a integridade vem do próprio repositório (tem_checksum).
    motivo = _bloqueio_politica_plugin(
        depto.tenant, _classificacao_do_preset(preset), tem_checksum=True
    )
    if motivo:
        messages.error(request, f"Ativação bloqueada pela Política de IA: {motivo}")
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

    # Guardrail da Política de IA (fail-closed) — ativação via formulário.
    motivo = _bloqueio_politica_plugin(
        depto.tenant, _classificacao_do_preset(preset), tem_checksum=True
    )
    if motivo:
        messages.error(request, f"Ativação bloqueada pela Política de IA: {motivo}")
        return redirect("plugin:plugin_lista")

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

    _sync_politica_plugin(request, depto.tenant, activation_ids=[activation.id])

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

    # Guardrail da Política de IA: só a reativação exige verificação (a
    # desativação sempre é permitida — quanto menos ativo, mais seguro).
    if not activation.is_active:
        plugin = activation.plugin
        if plugin is not None:
            motivo = _bloqueio_politica_plugin(
                depto.tenant,
                plugin.classificacao_seguranca,
                plugin.permissoes_exigidas or [],
                bool(plugin.checksum_sha256),
            )
        else:
            preset = activation.preset_origin
            motivo = _bloqueio_politica_plugin(
                depto.tenant,
                _classificacao_do_preset(preset) if preset else "baixo",
                tem_checksum=True,
            )
        if motivo:
            messages.error(request, f"Reativação bloqueada pela Política de IA: {motivo}")
            return redirect("plugin:plugin_detalhe", activation_id=activation_id)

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


@requerir_supervisor
def plugin_importar(request):
    """Importa um plugin via upload de arquivo .zip ou arquivos avulsos.

    Aceita:
    - um unico arquivo .zip (empacotamento padrao de mercado); ou
    - arquivos avulsos, sendo obrigatorio um manifest.json (ou plugin.json)
      entre eles.

    Reutiliza o pipeline existente em ``PluginRegistry.install_from_zip``
    (validacao de manifest, checksum SHA-256, componentes e auditoria) e
    anexa o pacote .zip ao campo ``Plugin.arquivo_zip`` para rastreabilidade.
    """
    if request.method != "POST":
        return render(request, "plugin/plugin_importar.html")

    arquivo_zip = request.FILES.get("arquivo_zip")
    arquivos_avulsos = request.FILES.getlist("arquivos_avulsos")

    if not arquivo_zip and not arquivos_avulsos:
        messages.error(
            request,
            "Selecione um arquivo .zip ou envie ao menos o manifest.json.",
        )
        return render(request, "plugin/plugin_importar.html")

    # Monta um BytesIO com o .zip a ser instalado, reutilizando o mesmo pipeline.
    if arquivo_zip:
        if not arquivo_zip.name.lower().endswith(".zip"):
            messages.error(request, "O arquivo enviado nao e um .zip valido.")
            return render(request, "plugin/plugin_importar.html")
        dados_zip = arquivo_zip.read()
        nome_arquivo = arquivo_zip.name
    else:
        nomes = [f.name for f in arquivos_avulsos]
        if "manifest.json" not in nomes and "plugin.json" not in nomes:
            messages.error(
                request,
                "Envie um manifest.json (ou plugin.json) entre os arquivos avulsos.",
            )
            return render(request, "plugin/plugin_importar.html")
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
            for f in arquivos_avulsos:
                zf.writestr(f.name, f.read())
        dados_zip = buffer.getvalue()
        nome_arquivo = "plugin-avulso.zip"

    # Guardrail da Política de IA (fail-closed): só o gate de habilitação
    # aqui ("baixo" com checksum OK só testa plugin_habilitado); a verificação
    # completa (classificação/permissões/checksum reais) roda após a instalação.
    depto = departamento_do(request)
    tenant = depto.tenant if depto else None
    if tenant is not None:
        motivo = _bloqueio_politica_plugin(tenant, "baixo", tem_checksum=True)
        if motivo:
            messages.error(request, f"Importação bloqueada pela Política de IA: {motivo}")
            return render(request, "plugin/plugin_importar.html")

    # Instala via registry (manifest, checksum, componentes e auditoria).
    ok, mensagem = plugin_registry.install_from_zip(io.BytesIO(dados_zip))

    if not ok:
        messages.error(request, f"Falha ao importar o plugin: {mensagem}")
        return render(request, "plugin/plugin_importar.html")

    # Anexa o pacote .zip ao registro do Plugin (arquivo_zip) para
    # rastreabilidade e reinstalacao futura. Nao bloqueia a importacao se
    # o armazenamento falhar — o plugin ja esta instalado.
    plugin = None
    try:
        manifest_dict, _arquivos = extrair_manifest_de_zip(io.BytesIO(dados_zip))
        plugin = Plugin.objects.get(name=manifest_dict["name"])
        plugin.arquivo_zip.save(nome_arquivo, ContentFile(dados_zip), save=True)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Nao foi possível anexar o .zip ao registro do plugin: %s", exc)

    # Verificação completa da política com os dados reais do plugin instalado:
    # se a política não permite, o plugin fica instalado porém desabilitado.
    if plugin is not None and tenant is not None:
        motivo = _bloqueio_politica_plugin(
            depto.tenant,
            plugin.classificacao_seguranca,
            plugin.permissoes_exigidas or [],
            bool(plugin.checksum_sha256),
        )
        if motivo:
            plugin.is_enabled = False
            plugin.save(update_fields=["is_enabled"])
            messages.warning(
                request,
                f"Plugin instalado, mas BLOQUEADO pela Política de IA: {motivo}",
            )
            return redirect("plugin:plugin_lista")

    messages.success(request, mensagem)
    return redirect("plugin:plugin_lista")
