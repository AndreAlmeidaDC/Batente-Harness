# TRACE: 008-alta-coesao-baixo-acoplamento | Views de auditoria de trilhas RAG (justificativa legal + chunks selecionados). | sha256:236daebc
"""Views de auditoria de trilhas RAG (justificativa legal + chunks selecionados).

Reaproveita a autorização de observabilidade (_pode_ver_observabilidade,
_tenant_permitido) de observabilidade/dashboard.py.
"""

from __future__ import annotations

import logging

from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.http import HttpRequest, HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from rag.models import RagTrilhaConsulta

logger = logging.getLogger(__name__)


def _employee_do_requerente(request) -> object | None:
    return getattr(request.user, "employee", None)


def _pode_ver_observabilidade(request) -> bool:
    if getattr(request.user, "is_superuser", False):
        return True
    employee = _employee_do_requerente(request)
    if not employee:
        return False
    if employee.is_department_admin or employee.is_tenant_admin:
        return True
    nivel = getattr(employee, "governance_level", None)
    return bool(nivel and nivel.pode_ver_auditoria)


def _tenant_permitido(request, tenant_id) -> bool:
    if request.user.is_superuser:
        return True
    employee = _employee_do_requerente(request)
    if employee is None:
        return False
    return str(employee.department.tenant_id) == str(tenant_id)


def _requer_observabilidade(view_func):
    @login_required
    def wrapper(request, *args, **kwargs):
        if not _pode_ver_observabilidade(request):
            return HttpResponseForbidden("Acesso restrito a observabilidade.")
        return view_func(request, *args, **kwargs)

    return wrapper


@_requer_observabilidade
def lista_trilhas_rag(request: HttpRequest):
    """Lista trilhas de consulta RAG do tenant do requerente."""
    employee = _employee_do_requerente(request)
    tenant_id = employee.department.tenant_id if employee else None

    trilhas = (
        RagTrilhaConsulta.objects.filter(tenant_id=tenant_id)
        .select_related("sessao", "department", "responsavel_compliance")
        .annotate(total_chunks=Count("chunks_selecionados"))
        .order_by("-created_at")
    )

    # Filtros opcionais
    sessao_id = request.GET.get("sessao")
    if sessao_id:
        trilhas = trilhas.filter(sessao_id=sessao_id)

    status = request.GET.get("status")
    if status:
        trilhas = trilhas.filter(status=status)

    periodo = request.GET.get("dias")
    if periodo:
        try:
            corte = timezone.now() - timezone.timedelta(days=int(periodo))
            trilhas = trilhas.filter(created_at__gte=corte)
        except ValueError:
            pass

    contexto = {
        "trilhas": trilhas[:200],
        "tenant_id": str(tenant_id),
        "filtro_sessao": sessao_id or "",
        "filtro_status": status or "",
        "filtro_dias": periodo or "",
    }
    return render(request, "observabilidade/rag_trilhas_lista.html", contexto)


@_requer_observabilidade
def detalhe_trilha_rag(request: HttpRequest, trilha_id: str):
    """Detalhe de uma trilha RAG com chunks selecionados e justificativa legal."""
    employee = _employee_do_requerente(request)
    trilha = get_object_or_404(RagTrilhaConsulta, id=trilha_id)

    if not _tenant_permitido(request, trilha.tenant_id):
        return HttpResponseForbidden("Trilha de outro tenant não pode ser consultada.")

    chunks = (
        trilha.chunks_selecionados.select_related("chunk__document")
        .order_by("posicao_ranking")
        .all()
    )

    contexto = {
        "trilha": trilha,
        "chunks": chunks,
        "total_chunks": chunks.count(),
    }
    return render(request, "observabilidade/rag_trilha_detalhe.html", contexto)


@_requer_observabilidade
@require_http_methods(["POST"])
def editar_justificativa_rag(request: HttpRequest, trilha_id: str):
    """Edita a justificativa legal e base legal de uma trilha RAG."""
    employee = _employee_do_requerente(request)
    trilha = get_object_or_404(RagTrilhaConsulta, id=trilha_id)

    if not _tenant_permitido(request, trilha.tenant_id):
        return HttpResponseForbidden("Trilha de outro tenant não pode ser consultada.")

    justificativa = request.POST.get("justificativa_legal", "").strip()
    base_legal = request.POST.get("base_legal", "").strip()

    trilha.justificativa_legal = justificativa
    trilha.base_legal = base_legal
    if justificativa or base_legal:
        trilha.responsavel_compliance = employee
    trilha.save(update_fields=["justificativa_legal", "base_legal", "responsavel_compliance"])

    return JsonResponse(
        {
            "ok": True,
            "trilha_id": str(trilha.id),
            "justificativa_legal": trilha.justificativa_legal,
            "base_legal": trilha.base_legal,
            "responsavel": (
                f"{employee.user.get_full_name() or employee.user.username}" if employee else ""
            ),
            "atualizado_em": timezone.now().isoformat(),
        }
    )


@_requer_observabilidade
def api_trilha_rag(request: HttpRequest, trilha_id: str):
    """API JSON de uma trilha RAG (para consumo por frontend externo)."""
    employee = _employee_do_requerente(request)
    trilha = get_object_or_404(RagTrilhaConsulta, id=trilha_id)

    if not _tenant_permitido(request, trilha.tenant_id):
        return HttpResponseForbidden("Trilha de outro tenant não pode ser consultada.")

    chunks = []
    for c in trilha.chunks_selecionados.select_related("chunk__document").order_by(
        "posicao_ranking"
    ):
        chunks.append(
            {
                "posicao": c.posicao_ranking,
                "chunk_id": str(c.chunk_id),
                "documento": c.chunk.document.document_name if c.chunk.document else "",
                "pagina": c.chunk.pagina,
                "secao": c.chunk.secao if hasattr(c.chunk, "secao") else None,
                "score": float(c.score_similaridade),
                "passou_threshold": c.passou_threshold,
                "criterio_selecao": c.criterio_selecao,
                "usado_no_contexto": c.usado_no_contexto,
                "justificativa_chunk": c.justificativa_chunk,
            }
        )

    return JsonResponse(
        {
            "id": str(trilha.id),
            "sessao": str(trilha.sessao_id),
            "turno": trilha.turno,
            "tenant": str(trilha.tenant_id),
            "department": str(trilha.department_id),
            "consulta_redigida": trilha.consulta_redigida,
            "modo": trilha.modo,
            "camadas": trilha.camadas,
            "top_k_solicitado": trilha.top_k_solicitado,
            "top_k_retornado": trilha.top_k_retornado,
            "similaridade_minima": float(trilha.similaridade_minima),
            "mmr_habilitado": trilha.mmr_habilitado,
            "duracao_ms": trilha.duracao_ms,
            "resultados_count": trilha.resultados_count,
            "status": trilha.status,
            "erro": trilha.erro,
            "decisao_politica": trilha.decisao_politica,
            "justificativa_legal": trilha.justificativa_legal,
            "base_legal": trilha.base_legal,
            "responsavel_compliance": (
                str(trilha.responsavel_compliance_id) if trilha.responsavel_compliance_id else None
            ),
            "created_at": trilha.created_at.isoformat(),
            "chunks": chunks,
        }
    )
