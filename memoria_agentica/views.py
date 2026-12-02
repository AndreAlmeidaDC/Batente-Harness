# TRACE: 008-alta-coesao-baixo-acoplamento | Views do app Memoria Agêntica. | sha256:0aa567f5
# TRACE: 008-alta-coesao-baixo-acoplamento | Views do app memoria_agentica. | sha256:pendente
"""Views do app Memoria Agêntica."""

from __future__ import annotations

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render

from multi_tenant.models import Department

from .models import ConfiguracaoMemoria


def _tenant_do_usuario(request):
    """Retorna o tenant do usuário logado."""
    tenant = getattr(request, "tenant", None)
    if tenant is None and request.user.is_authenticated:
        employee = getattr(request.user, "employee", None)
        if employee is not None:
            tenant = employee.department.tenant
    return tenant


def configuracao_memoria(request):
    """UI de configuração de memória por tenant/departamento/agente/usuário.

    Permite ao supervisor configurar quais camadas de memória estão
    habilitadas, o orçamento de dreaming, retenção e outras opções.
    """
    tenant = _tenant_do_usuario(request)
    if tenant is None:
        from django.http import HttpResponseForbidden

        return HttpResponseForbidden("Tenant não encontrado.")

    if request.method == "POST":
        acao = request.POST.get("acao", "salvar")

        if acao == "salvar":
            _salvar_configuracao(request, tenant)
            messages.success(request, "Configuração de memória salva com sucesso.")
        elif acao == "excluir":
            config_id = request.POST.get("config_id")
            if config_id:
                ConfiguracaoMemoria.objects.filter(id=config_id, tenant=tenant).delete()
                messages.success(request, "Configuração excluída com sucesso.")

        return redirect("memoria_agentica:configuracao")

    # Listar configurações existentes
    configuracoes = ConfiguracaoMemoria.objects.filter(tenant=tenant).select_related(
        "department", "agente", "usuario"
    )

    return render(
        request,
        "memoria_agentica/configuracao.html",
        {
            "tenant": tenant,
            "configuracoes": configuracoes,
        },
    )


def _salvar_configuracao(request, tenant):
    """Salva ou atualiza uma ConfiguracaoMemoria."""
    config_id = request.POST.get("config_id")
    escopo_tipo = request.POST.get("escopo_tipo", "tenant")
    departamento_id = request.POST.get("departamento_id") or None
    agente_id = request.POST.get("agente_id") or None
    usuario_id = request.POST.get("usuario_id") or None

    # Buscar ou criar configuração
    if config_id:
        configuracao = get_object_or_404(ConfiguracaoMemoria, id=config_id, tenant=tenant)
    else:
        configuracao = ConfiguracaoMemoria(tenant=tenant)

    # Definir escopo (exatamente um)
    configuracao.tenant = tenant if escopo_tipo == "tenant" else None
    configuracao.department = (
        Department.objects.get(id=departamento_id, tenant=tenant)
        if departamento_id and escopo_tipo == "department"
        else None
    )
    configuracao.agente_id = agente_id if escopo_tipo == "agente" else None
    configuracao.usuario_id = usuario_id if escopo_tipo == "usuario" else None

    # Camadas habilitadas
    configuracao.working_habilitado = request.POST.get("working_habilitado") == "on"
    configuracao.episodic_habilitado = request.POST.get("episodic_habilitado") == "on"
    configuracao.semantic_habilitado = request.POST.get("semantic_habilitado") == "on"
    configuracao.procedural_habilitado = request.POST.get("procedural_habilitado") == "on"

    # Compartilhamento
    configuracao.compartilhar_com_superiores = (
        request.POST.get("compartilhar_com_superiores") == "on"
    )
    configuracao.compartilhar_com_inferiores = (
        request.POST.get("compartilhar_com_inferiores") == "on"
    )
    configuracao.permitir_memoria_entre_usuarios = (
        request.POST.get("permitir_memoria_entre_usuarios") == "on"
    )

    # Dreaming
    configuracao.dreaming_habilitado = request.POST.get("dreaming_habilitado") == "on"
    configuracao.dreaming_frequencia = request.POST.get("dreaming_frequencia", "diario")
    configuracao.dreaming_revisao_humana = request.POST.get("dreaming_revisao_humana") == "on"
    configuracao.dreaming_budget_tokens = int(
        request.POST.get("dreaming_budget_tokens", 50000) or 50000
    )

    # Limites
    configuracao.max_notas_por_escopo = int(request.POST.get("max_notas_por_escopo", 1000) or 1000)
    configuracao.max_episodios_por_sessao = int(
        request.POST.get("max_episodios_por_sessao", 100) or 100
    )
    configuracao.retencao_episodios_dias = int(
        request.POST.get("retencao_episodios_dias", 90) or 90
    )
    configuracao.retencao_notas_dias = int(request.POST.get("retencao_notas_dias", 365) or 365)
    configuracao.min_confianca_injecao = max(
        0.0, min(1.0, float(request.POST.get("min_confianca_injecao", 0.3) or 0.3))
    )
    configuracao.max_itens_injecao = max(
        1, min(50, int(request.POST.get("max_itens_injecao", 10) or 10))
    )
    configuracao.max_tokens_injecao = max(
        100, min(8000, int(request.POST.get("max_tokens_injecao", 1200) or 1200))
    )

    # Privacidade
    configuracao.anonimizar_dados_sensiveis = request.POST.get("anonimizar_dados_sensiveis") == "on"
    configuracao.legado_leitura_habilitado = request.POST.get("legado_leitura_habilitado") == "on"

    configuracao.save()
    return configuracao


def listar_memorias(request):
    """UI de visualização de memórias por tenant."""
    tenant = _tenant_do_usuario(request)
    if tenant is None:
        from django.http import HttpResponseForbidden

        return HttpResponseForbidden("Tenant não encontrado.")

    from .models import MemoriaNota

    memorias = (
        MemoriaNota.objects.filter(tenant=tenant)
        .select_related("department", "agente", "usuario")
        .order_by("-criado_em")[:100]
    )

    return render(
        request,
        "memoria_agentica/listar_memorias.html",
        {
            "tenant": tenant,
            "memorias": memorias,
        },
    )


def revisar_dreaming(request):
    """UI de revisão de dreaming — aprovar/rejeitar mudanças propostas."""
    tenant = _tenant_do_usuario(request)
    if tenant is None:
        from django.http import HttpResponseForbidden

        return HttpResponseForbidden("Tenant não encontrado.")

    from .models import DreamingJob

    jobs_pendentes = DreamingJob.objects.filter(
        tenant=tenant,
        status="aguardando_aprovacao",
    ).order_by("-criado_em")

    if request.method == "POST":
        job_id = request.POST.get("job_id")
        acao = request.POST.get("acao", "aprovar")

        job = get_object_or_404(DreamingJob, id=job_id, tenant=tenant)

        if acao == "aprovar":
            job.status = "concluido"
            job.aprovado_por = request.user
            from django.utils import timezone

            job.aprovado_em = timezone.now()
            job.save(update_fields=["status", "aprovado_por", "aprovado_em"])
            messages.success(request, "Mudanças do dreaming aprovadas e aplicadas.")
        elif acao == "rejeitar":
            job.status = "falhou"
            job.erro = "Rejeitado na revisão humana"
            job.save(update_fields=["status", "erro"])
            messages.warning(request, "Mudanças do dreaming rejeitadas.")

        return redirect("memoria_agentica:revisar_dreaming")

    return render(
        request,
        "memoria_agentica/revisar_dreaming.html",
        {
            "tenant": tenant,
            "jobs_pendentes": jobs_pendentes,
        },
    )


def metricas_memoria(request):
    """Endpoint JSON de métricas/salubridade da memória agêntica (C1/C3)."""
    from django.http import JsonResponse

    tenant = _tenant_do_usuario(request)
    if tenant is None:
        return JsonResponse({"erro": "tenant_nao_encontrado"}, status=403)
    if not request.user.is_authenticated:
        return JsonResponse({"erro": "nao_autenticado"}, status=401)

    from .services.metricas import snapshot_metricas

    contadores = snapshot_metricas()
    injecoes = contadores.get("injecoes", 0)
    bloqueios = contadores.get("bloqueios", 0)
    quarentena = contadores.get("quarentena", 0)
    recuperados = contadores.get("itens_recuperados.sum", 0)
    injetados = contadores.get("itens_injetados.sum", 0)

    # SLOs simples (documentados): bloqueios por política esperados quando sem config;
    # quarentena deve ser baixa; injeção não deve ficar vazia sistematicamente.
    slo = {
        "bloqueio_taxa": (bloqueios / injecoes) if injecoes else 0.0,
        "quarentena_total": quarentena,
        "itens_recuperados_total": recuperados,
        "itens_injetados_total": injetados,
        "status": "ok",
    }
    if injecoes >= 20 and (bloqueios / injecoes) > 0.5:
        slo["status"] = "atencao"
    if quarentena >= 50:
        slo["status"] = "atencao"

    return JsonResponse(
        {
            "tenant_id": str(tenant.id),
            "contadores": contadores,
            "slo": slo,
        }
    )


def dashboard_memoria(request):
    """Dashboard visual simples de salubridade da memória (C1)."""
    from django.http import HttpResponseForbidden

    tenant = _tenant_do_usuario(request)
    if tenant is None:
        return HttpResponseForbidden("Tenant não encontrado.")
    if not request.user.is_authenticated:
        return HttpResponseForbidden("Não autenticado.")

    from .models import MemoriaGovernancaEvento, MemoriaNota
    from .services.metricas import snapshot_metricas

    contadores = snapshot_metricas()
    contexto = {
        "tenant": tenant,
        "contadores": contadores,
        "total_notas": MemoriaNota.objects.filter(tenant=tenant).count(),
        "notas_quarentenadas": MemoriaNota.objects.filter(tenant=tenant, quarentenada=True).count(),
        "notas_expiradas": MemoriaNota.objects.filter(tenant=tenant, expirada=True).count(),
        "eventos_recentes": MemoriaGovernancaEvento.objects.filter(tenant=tenant)[:20],
    }
    return render(request, "memoria_agentica/dashboard.html", contexto)


def metricas_prometheus(request):
    """Exporta métricas de memória em formato Prometheus text plain."""
    from django.http import HttpResponse, HttpResponseForbidden

    tenant = _tenant_do_usuario(request)
    if tenant is None:
        return HttpResponseForbidden("Tenant não encontrado.")
    if not request.user.is_authenticated:
        return HttpResponseForbidden("Não autenticado.")

    from .services.metricas import snapshot_metricas

    c = snapshot_metricas()
    linhas = [
        "# HELP memoria_injecoes_total Injeções de memória avaliadas",
        "# TYPE memoria_injecoes_total counter",
        f"memoria_injecoes_total {c.get('injecoes', 0)}",
        "# HELP memoria_bloqueios_total Bloqueios por política/config",
        "# TYPE memoria_bloqueios_total counter",
        f"memoria_bloqueios_total {c.get('bloqueios', 0)}",
        "# HELP memoria_quarentena_total Itens quarentenados",
        "# TYPE memoria_quarentena_total counter",
        f"memoria_quarentena_total {c.get('quarentena', 0)}",
        "# HELP memoria_itens_recuperados_total Itens recuperados",
        "# TYPE memoria_itens_recuperados_total counter",
        f"memoria_itens_recuperados_total {c.get('itens_recuperados.sum', 0)}",
        "# HELP memoria_itens_injetados_total Itens injetados",
        "# TYPE memoria_itens_injetados_total counter",
        f"memoria_itens_injetados_total {c.get('itens_injetados.sum', 0)}",
    ]
    return HttpResponse("\n".join(linhas) + "\n", content_type="text/plain; version=0.0.4")
