# TRACE: 008-alta-coesao-baixo-acoplamento | Views da base de conhecimento RAG em camadas (empresa/departamento/agente). | sha256:b62279ea
"""Views da base de conhecimento RAG em camadas (empresa/departamento/agente)."""

import logging
import tempfile
from pathlib import Path

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render

from interface_no_code.forms import DocumentoForm
from interface_no_code.permissoes_ui import departamento_do, requerir_supervisor, tenant_do
from rag.models import RagChunk, RagDocumento

logger = logging.getLogger(__name__)


@requerir_supervisor
def documentos(request):
    """Lista de documentos da empresa, agrupados por camada de escopo."""
    tenant = tenant_do(request)
    depto = departamento_do(request)
    docs_empresa = RagDocumento.objects.filter(tenant=tenant, escopo="empresa").order_by(
        "-created_at"
    )
    docs_departamento = (
        RagDocumento.objects.filter(department__tenant=tenant, escopo="departamento")
        .select_related("department")
        .order_by("-created_at")
    )
    docs_agente = (
        RagDocumento.objects.filter(department__tenant=tenant, escopo="agente")
        .select_related("agent_template")
        .order_by("-created_at")
    )

    from agente_runtime.models import AgentTemplate
    from multi_tenant.models import Department

    departamentos = Department.objects.filter(tenant=tenant).order_by("name")
    agentes = AgentTemplate.objects.filter(department__tenant=tenant).order_by("name")

    return render(
        request,
        "interface_no_code/conhecimento/documentos.html",
        {
            "docs_empresa": docs_empresa,
            "docs_departamento": docs_departamento,
            "docs_agente": docs_agente,
            "departamentos": departamentos,
            "agentes": agentes,
            "departamento": depto,
            "tenant": tenant,
        },
    )


@requerir_supervisor
def enviar_documento(request):
    """Recebe um arquivo e indexa na camada de escopo escolhida."""
    from rag.pipeline import indexar_documento

    tenant = tenant_do(request)
    depto = departamento_do(request)
    form = DocumentoForm(request.POST or None, request.FILES or None, tenant=tenant)
    if request.method == "POST" and form.is_valid():
        arquivo = form.cleaned_data["arquivo"]
        if arquivo.size == 0:
            messages.error(request, "O arquivo está vazio.")
            return redirect("interface_no_code:conhecimento")

        with tempfile.NamedTemporaryFile(
            "wb", suffix=Path(arquivo.name).suffix, delete=False
        ) as tmp:
            for pedaco in arquivo.chunks():
                tmp.write(pedaco)
            caminho = tmp.name

        try:
            escopo = form.cleaned_data["escopo"]
            agent_template = form.cleaned_data.get("agent_template")
            doc = indexar_documento(
                depto,
                caminho,
                escopo=escopo,
                agent_template=agent_template,
            )
            if doc.status == "INDEXED":
                messages.success(
                    request,
                    f"'{doc.document_name}' indexado na camada "
                    f"{doc.get_escopo_display()} com {doc.chunk_total} chunks.",
                )
            else:
                messages.error(
                    request,
                    f"Falha ao indexar '{doc.document_name}': {doc.erro or 'erro desconhecido'}.",
                )
        except Exception as exc:  # noqa: BLE001
            logger.exception("Falha ao enviar documento %s", arquivo.name)
            detalhe = str(exc)
            messages.error(
                request,
                f"Nao foi possivel processar o arquivo: {detalhe}",
            )
        finally:
            Path(caminho).unlink(missing_ok=True)
        return redirect("interface_no_code:conhecimento")

    return render(
        request,
        "interface_no_code/conhecimento/enviar.html",
        {"form": form, "departamento": depto, "tenant": tenant},
    )


@requerir_supervisor
def documento_detalhe(request, documento_id):
    """Detalhe de um documento da empresa com seus chunks."""
    tenant = tenant_do(request)
    depto = departamento_do(request)
    doc = get_object_or_404(
        RagDocumento.objects.filter(department__tenant=tenant)
        | RagDocumento.objects.filter(tenant=tenant, escopo="empresa"),
        pk=documento_id,
    )
    chunks = RagChunk.objects.filter(document=doc).order_by("chunk_index")
    return render(
        request,
        "interface_no_code/conhecimento/documento_detalhe.html",
        {"documento": doc, "chunks": chunks, "departamento": depto},
    )
