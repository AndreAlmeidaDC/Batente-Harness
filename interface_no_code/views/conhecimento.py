# TRACE: 008-alta-coesao-baixo-acoplamento | Views conhecimento: RAG e melhorar texto | sha256:c3d4e5f6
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
        return JsonResponse({
            "texto_melhorado": resultado["content"],
            "tokens": resultado.get("usage", {}),
        })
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
        qs = qs.filter(department_id=department_id, escopo="departamento")
    elif escopo == "agente" and agent_template_id:
        qs = qs.filter(agent_template_id=agent_template_id, escopo="agente")
    else:
        qs = qs.none()

    docs = list(qs.values("id", "document_name", "mime_type", "chunk_total", "created_at")[:50])
    return JsonResponse({"documentos": docs})


@login_required
@require_http_methods(["POST"])
def upload_conhecimento(request):
    """Upload de documento para o RAG."""
    tenant = getattr(request, "tenant", None)
    if tenant is None:
        return JsonResponse({"error": "Tenant não resolvido"}, status=403)

    arquivo = request.FILES.get("arquivo")
    escopo = request.POST.get("escopo", "empresa")
    department_id = request.POST.get("department_id")
    agent_template_id = request.POST.get("agent_template_id")

    if not arquivo:
        return JsonResponse({"error": "Nenhum arquivo enviado"}, status=400)

    from rag.models import RagDocumento

    kwargs = {
        "escopo": escopo,
        "tenant": tenant,
        "document_name": arquivo.name,
        "mime_type": arquivo.content_type or "",
    }
    if escopo == "departamento" and department_id:
        kwargs["department_id"] = department_id
    elif escopo == "agente" and agent_template_id:
        kwargs["agent_template_id"] = agent_template_id

    doc = RagDocumento.objects.create(**kwargs)

    return JsonResponse({
        "id": str(doc.id),
        "document_name": doc.document_name,
        "status": doc.status,
    })