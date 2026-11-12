# TRACE: 008-alta-coesao-baixo-acoplamento | `listar_conhecimento`, `upload_conhecimento`, `melhorar_texto` | sha256:be1ad8c0
"""Views de base de conhecimento e melhoria de texto via LLM.

Este módulo contém views relacionadas ao RAG (Retrieval-Augmented Generation)
e melhoria de texto via LLM do tenant.
Responsabilidade: Upload/listagem de documentos RAG, melhoria de texto via LLM.
"""

from __future__ import annotations

import json
import logging

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods

logger = logging.getLogger(__name__)


@login_required
@require_http_methods(["POST"])
def melhorar_texto(request):
    """Endpoint para melhorar texto usando o LLM do tenant."""
    tenant = getattr(request, "tenant", None)
    if tenant is None:
        return JsonResponse({"error": "Tenant não resolvido"}, status=403)

    texto = request.POST.get("texto", "").strip()
    campo = request.POST.get("campo", "objetivos")

    if not texto:
        return JsonResponse({"error": "Texto vazio"}, status=400)

    prompts = {
        "objetivos": (
            "Melhore o texto a seguir para ser uma descrição clara e objetiva "
            "dos objetivos de um agente de IA. Mantenha o significado original, "
            "mas melhore: gramática, clareza, concisão. "
            "Retorne APENAS o texto melhorado, sem explicações.\n\nTexto:"
        ),
        "amostra_voz": (
            "Analise a amostra de tom de voz abaixo e sugira uma versão "
            "melhorada, mais profissional e consistente. "
            "Retorne APENAS o texto melhorado, sem explicações.\n\nTexto:"
        ),
        "cargo": (
            "Melhore o título/cargo abaixo para ser mais profissional e descritivo. "
            "Retorne APENAS o texto melhorado, sem explicações.\n\nTexto:"
        ),
    }

    prompt_base = prompts.get(campo, prompts["objetivos"])

    try:
        from billing_byok.services.roteador import RoteadorLLM, RoteamentoError

        roteador = RoteadorLLM()
        resultado = roteador.chamar(
            tenant_id=str(tenant.id),
            messages=[
                {"role": "system", "content": prompt_base},
                {"role": "user", "content": texto},
            ],
            max_tokens=2048,
        )
        return JsonResponse(
            {
                "texto_melhorado": resultado["content"],
                "tokens": resultado.get("usage", {}),
            }
        )
    except RoteamentoError as exc:
        return JsonResponse({"error": str(exc)}, status=502)
    except Exception as exc:
        logger.exception("Erro ao melhorar texto via LLM")
        return JsonResponse({"error": f"Erro interno: {exc}"}, status=500)


@login_required
@require_http_methods(["GET"])
def listar_conhecimento(request):
    """Lista documentos RAG disponíveis para o tenant/departamento/agente."""
    tenant = getattr(request, "tenant", None)
    if tenant is None:
        return JsonResponse({"error": "Tenant não resolvido"}, status=403)

    escopo = request.GET.get("escopo", "empresa")
    department_id = request.GET.get("department_id")
    agent_template_id = request.GET.get("agent_template_id")

    from rag.models import RagDocumento

    qs = RagDocumento.objects.filter(status="INDEXED")

    if escopo == "empresa":
        qs = qs.filter(tenant=tenant, escopo="empresa")
    elif escopo == "departamento" and department_id:
        # Documento de departamento nasce com tenant=NULL (padrao do
        # pipeline) — o escopo e garantido pelo department__tenant (T144).
        qs = qs.filter(
            department_id=department_id,
            department__tenant=tenant,
            escopo="departamento",
        )
    elif escopo == "agente" and agent_template_id:
        qs = qs.filter(
            agent_template_id=agent_template_id,
            agent_template__department__tenant=tenant,
            escopo="agente",
        )
    else:
        qs = qs.none()

    docs = list(qs.values("id", "document_name", "mime_type", "chunk_total", "created_at")[:50])
    return JsonResponse({"documentos": docs})


@login_required
@require_http_methods(["POST"])
def upload_conhecimento(request):
    """Upload de documento para o RAG — processa até INDEXED ou FAILED (T144).

    O arquivo é indexado de forma síncrona pelo pipeline: o registro nasce
    dentro de ``indexar_documento`` e termina na mesma chamada em
    ``INDEXED`` ou ``FAILED``. ``PENDING`` órfão (processo morto no meio)
    é convertido em ``FAILED`` pela task ``rag.tasks.marcar_pendentes_obsoletos``.
    """
    tenant = getattr(request, "tenant", None)
    if tenant is None:
        return JsonResponse({"error": "Tenant não resolvido"}, status=403)

    arquivo = request.FILES.get("arquivo")
    escopo = request.POST.get("escopo", "empresa")
    department_id = request.POST.get("department_id")
    agent_template_id = request.POST.get("agent_template_id")

    if not arquivo:
        return JsonResponse({"error": "Nenhum arquivo enviado"}, status=400)

    from agente_runtime.models import AgentTemplate
    from multi_tenant.models import Department

    agente = None
    if escopo == "departamento":
        depto = (
            Department.objects.filter(pk=department_id, tenant=tenant).first()
            if department_id
            else None
        )
        if depto is None:
            return JsonResponse({"error": "Departamento inválido"}, status=400)
    elif escopo == "agente":
        agente = (
            AgentTemplate.objects.filter(pk=agent_template_id, department__tenant=tenant).first()
            if agent_template_id
            else None
        )
        if agente is None:
            return JsonResponse({"error": "Agente inválido"}, status=400)
        depto = agente.department
    elif escopo == "empresa":
        # Ancora do indexacao num department do proprio tenant (o pipeline
        # deriva o tenant dele; o registro fica com tenant= do escopo empresa).
        depto = (
            Department.objects.filter(pk=department_id, tenant=tenant).first()
            if department_id
            else None
        ) or Department.objects.filter(tenant=tenant).order_by("name").first()
        if depto is None:
            return JsonResponse(
                {"error": "Tenant sem departamento para ancorar a indexação"},
                status=400,
            )
    else:
        return JsonResponse({"error": "Escopo inválido"}, status=400)

    import tempfile
    from pathlib import Path

    from rag.pipeline import indexar_documento

    sufixo = Path(arquivo.name).suffix
    with tempfile.NamedTemporaryFile("wb", suffix=sufixo, delete=False) as tmp:
        for pedaco in arquivo.chunks():
            tmp.write(pedaco)
        caminho = tmp.name

    try:
        doc = indexar_documento(
            depto,
            caminho,
            escopo=escopo,
            agent_template=agente,
            metadados_doc={
                "document_name": arquivo.name,
                "mime_type": arquivo.content_type or "",
            },
        )
    except Exception as exc:  # noqa: BLE001
        # So sobe excecao antes de criar o registro (escopo/arquivo) —
        # depois disso o contrato e retornar doc FAILED (T144).
        logger.exception("Upload de conhecimento falhou: %s", arquivo.name)
        return JsonResponse({"error": f"Não foi possível processar o arquivo: {exc}"}, status=400)
    finally:
        Path(caminho).unlink(missing_ok=True)

    carga = {"id": str(doc.id), "document_name": doc.document_name, "status": doc.status}
    if doc.status == "INDEXED":
        carga["chunk_total"] = doc.chunk_total
    else:
        carga["error"] = doc.erro or "erro desconhecido"
    return JsonResponse(carga)
