# TRACE: 008-alta-coesao-baixo-acoplamento | Configurações consolidadas | sha256:92b1a355
"""View de configuracoes consolidadas do tenant."""

from django.conf import settings
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render

from agente_runtime.models import AgentTemplate
from billing_byok.models import TenantByokConfig, TenantModelConfig
from ferramentas.models import RestToolConfig
from interface_no_code.permissoes_ui import requerir_supervisor, tenant_do
from mcp_hub.models import McpServerConnector
from multi_tenant.models import Department, Tenant
from rag.embeddings import erro_dimensao_modelo, invalidar_cache
from rag.models import EMBEDDING_MODEL_CHOICES, EMBEDDING_PROVIDER_MAP, TenantRagConfig
from rag.services.politica_modelos import decidir_envio, politica_vigente


@requerir_supervisor
def configuracoes(request):
    """Pagina consolidada de configuracoes do tenant."""
    tenant = tenant_do(request)

    byok = TenantByokConfig.objects.filter(tenant=tenant).first()
    llm_configs = TenantModelConfig.objects.filter(tenant=tenant).order_by(
        "-is_active", "-created_at"
    )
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

    rag_config = TenantRagConfig.objects.filter(tenant=tenant).first()

    return render(
        request,
        "interface_no_code/configuracoes.html",
        {
            "tenant": tenant,
            "byok": byok,
            "llm_configs": llm_configs,
            "departamentos": departamentos,
            "ferramentas": ferramentas,
            "rest_tools": rest_tools,
            "provider": provider,
            "modelo": modelo,
            "tenant_default_model": tenant_default_model,
            "rag_config": rag_config,
            "embedding_model_choices": EMBEDDING_MODEL_CHOICES,
        },
    )


@requerir_supervisor
def configuracoes_departamento(request, dept_id=None):
    """Edicao de departamento."""
    tenant = tenant_do(request)
    dept = get_object_or_404(Department, tenant=tenant, pk=dept_id) if dept_id else None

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


def _erro_politica_modelo(tenant: Tenant, modelo: str) -> str | None:
    """Mensagem quando a política corporativa nega o modelo, ou ``None``.

    Args:
        tenant: dono da configuração (informativo para a decisão).
        modelo: valor do campo ``modelo_embeddings``.

    Returns:
        Mensagem de erro pt-BR, ou ``None`` se o modelo for de modelo
        local ou tiver autorização externa vigente.
    """
    provedor_externo = EMBEDDING_PROVIDER_MAP.get(modelo)
    if provedor_externo is None:
        return None
    decisao = decidir_envio(tenant, modelo=modelo, provedor_externo=provedor_externo)
    if decisao.permitido:
        return None
    return (
        f"Modelo '{modelo}' nao autorizado pela politica corporativa de "
        "processamento externo (motivo: " + decisao.motivo + ")."
    )


def _modelos_bloqueados(tenant: Tenant) -> set[str]:
    """Modelos de API cujo provedor a política corporativa não autoriza."""
    bloqueados: set[str] = set()
    for valor, _rotulo in EMBEDDING_MODEL_CHOICES:
        provedor_externo = EMBEDDING_PROVIDER_MAP.get(valor)
        if provedor_externo is None:
            continue
        decisao = decidir_envio(tenant, modelo=valor, provedor_externo=provedor_externo)
        if not decisao.permitido:
            bloqueados.add(valor)
    return bloqueados


def _camadas_por_agente(tenant: Tenant) -> list[dict]:
    """Flags de camada de RAG por agente (empresa desabilitada por padrão)."""
    return [
        {
            "nome": nome,
            "camadas": list(camadas or []),
            "empresa_ativa": "empresa" in (camadas or []),
        }
        for nome, camadas in AgentTemplate.objects.filter(department__tenant=tenant)
        .order_by("name")
        .values_list("name", "rag_camadas")
    ]


@requerir_supervisor
def configuracoes_rag(request):
    """Edicao da configuracao RAG (embeddings + chunking) do tenant.

    A política corporativa de processamento externo é superior à
    configuração do tenant (RN-02): modelos de API cujo provedor ela não
    autoriza são recusados no POST e aparecem bloqueados no GET, junto
    com a política efetiva e as flags de camada de cada agente (empresa
    desabilitada por padrão).
    """
    tenant = tenant_do(request)
    rag_config = TenantRagConfig.objects.filter(tenant=tenant).first()

    if request.method == "POST":
        modelo = request.POST.get("modelo_embeddings", "").strip()
        embedding_api_key = request.POST.get("embedding_api_key", "").strip()
        chunk_modo = request.POST.get("chunk_modo", "caracteres").strip()
        chunk_tamanho = request.POST.get("chunk_tamanho", "5000")
        chunk_overlap = request.POST.get("chunk_overlap", "10")
        chunk_overlap_tipo = request.POST.get("chunk_overlap_tipo", "percentual").strip()
        similaridade_minima = request.POST.get("similaridade_minima", "0.500")
        top_k_padrao = request.POST.get("top_k_padrao", "20")

        if not modelo:
            messages.error(request, "Selecione um modelo de embeddings.")
            return redirect("interface_no_code:configuracoes_rag")

        erro_politica = _erro_politica_modelo(tenant, modelo)
        if erro_politica:
            messages.error(request, erro_politica)
            return redirect("interface_no_code:configuracoes_rag")

        erro_modelo = erro_dimensao_modelo(modelo)
        if erro_modelo:
            messages.error(request, erro_modelo)
            return redirect("interface_no_code:configuracoes_rag")

        if modelo.startswith("api_") and not embedding_api_key:
            messages.warning(
                request,
                "Modelo de API selecionado. Se nao informar a chave, o modelo nao funcionara.",
            )

        if chunk_modo not in ("caracteres", "paragrafos"):
            messages.error(request, "Modo de chunking invalido.")
            return redirect("interface_no_code:configuracoes_rag")

        if chunk_overlap_tipo not in ("quantidade", "percentual"):
            messages.error(request, "Tipo de overlap invalido.")
            return redirect("interface_no_code:configuracoes_rag")

        try:
            chunk_tamanho = int(chunk_tamanho)
            chunk_overlap = int(chunk_overlap)
            similaridade_minima = float(similaridade_minima)
            top_k_padrao = int(top_k_padrao)
        except ValueError:
            messages.error(request, "Valores numericos invalidos.")
            return redirect("interface_no_code:configuracoes_rag")

        if chunk_modo == "caracteres":
            if chunk_tamanho < 100 or chunk_tamanho > 10000:
                messages.error(
                    request, "Tamanho do chunk (caracteres) deve ser entre 100 e 10.000."
                )
                return redirect("interface_no_code:configuracoes_rag")
        else:
            if chunk_tamanho < 1 or chunk_tamanho > 50:
                messages.error(request, "Tamanho do chunk (paragrafos) deve ser entre 1 e 50.")
                return redirect("interface_no_code:configuracoes_rag")

        if chunk_overlap_tipo == "percentual":
            if chunk_overlap < 1 or chunk_overlap > 99:
                messages.error(request, "Overlap percentual deve ser entre 1% e 99%.")
                return redirect("interface_no_code:configuracoes_rag")
        else:
            if chunk_overlap < 0 or chunk_overlap >= chunk_tamanho:
                messages.error(
                    request, "Overlap quantitativo deve ser menor que o tamanho do chunk."
                )
                return redirect("interface_no_code:configuracoes_rag")

        if not (0 <= similaridade_minima <= 1):
            messages.error(request, "Similaridade minima deve ser entre 0.0 e 1.0.")
            return redirect("interface_no_code:configuracoes_rag")

        if top_k_padrao < 1 or top_k_padrao > 100:
            messages.error(request, "Top K deve ser entre 1 e 100.")
            return redirect("interface_no_code:configuracoes_rag")

        if rag_config:
            rag_config.modelo_embeddings = modelo
            rag_config.embedding_api_key = embedding_api_key
            rag_config.chunk_modo = chunk_modo
            rag_config.chunk_tamanho = chunk_tamanho
            rag_config.chunk_overlap = chunk_overlap
            rag_config.chunk_overlap_tipo = chunk_overlap_tipo
            rag_config.similaridade_minima = similaridade_minima
            rag_config.top_k_padrao = top_k_padrao
            rag_config.save()
        else:
            rag_config = TenantRagConfig.objects.create(
                tenant=tenant,
                modelo_embeddings=modelo,
                embedding_api_key=embedding_api_key,
                chunk_modo=chunk_modo,
                chunk_tamanho=chunk_tamanho,
                chunk_overlap=chunk_overlap,
                chunk_overlap_tipo=chunk_overlap_tipo,
                similaridade_minima=similaridade_minima,
                top_k_padrao=top_k_padrao,
            )

        messages.success(request, "Configuracao RAG atualizada com sucesso.")
        invalidar_cache()
        return redirect("interface_no_code:configuracoes")

    return render(
        request,
        "interface_no_code/config_rag.html",
        {
            "rag_config": rag_config,
            "embedding_model_choices": EMBEDDING_MODEL_CHOICES,
            "politica": politica_vigente(),
            "modelos_bloqueados": _modelos_bloqueados(tenant),
            "camadas_por_agente": _camadas_por_agente(tenant),
        },
    )
