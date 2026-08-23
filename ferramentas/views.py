"""Views do app Ferramentas — gestao de tools REST."""

import json
import logging

from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render

from interface_no_code.permissoes_ui import departamento_do, requerir_supervisor
from ferramentas.models import RestToolConfig

logger = logging.getLogger(__name__)


@requerir_supervisor
def ferramenta_lista(request):
    """Lista de tools REST do departamento + presets de APIs publicas."""
    depto = departamento_do(request)
    busca = request.GET.get("q", "").strip()

    tools = RestToolConfig.objects.filter(tenant=depto.tenant)

    if busca:
        tools = tools.filter(
            Q(nome__icontains=busca)
            | Q(descricao__icontains=busca)
            | Q(url__icontains=busca)
        )

    ativas = tools.filter(is_active=True)
    inativas = tools.filter(is_active=False)

    return render(
        request,
        "ferramentas/lista.html",
        {
            "ativas": ativas,
            "inativas": inativas,
            "busca": busca,
            "total": tools.count(),
            "departamento": depto,
        },
    )


@requerir_supervisor
def ferramenta_form(request, tool_id=None):
    """Cria ou edita uma tool REST."""
    depto = departamento_do(request)
    tool = None
    if tool_id:
        tool = get_object_or_404(RestToolConfig, pk=tool_id, tenant=depto.tenant)

    if request.method == "POST":
        nome = request.POST.get("nome", "").strip()
        descricao = request.POST.get("descricao", "").strip()
        method = request.POST.get("method", "GET")
        url = request.POST.get("url", "").strip()
        headers_raw = request.POST.get("headers", "{}").strip()
        body_template = request.POST.get("body_template", "").strip()
        auth_type = request.POST.get("auth_type", "none")
        auth_header = request.POST.get("auth_header", "Authorization").strip()
        auth_prefix = request.POST.get("auth_prefix", "Bearer").strip()
        response_mapping = request.POST.get("response_mapping", "").strip()
        requer_aprovacao = request.POST.get("requer_aprovacao") == "on"
        is_active = request.POST.get("is_active") == "on" or not tool

        try:
            headers = json.loads(headers_raw) if headers_raw else {}
        except json.JSONDecodeError:
            headers = {}
            messages.warning(request, "Headers JSON invalido. Ignorado.")

        if not nome or not url:
            messages.error(request, "Nome e URL sao obrigatorios.")
        else:
            if tool:
                tool.nome = nome
                tool.descricao = descricao
                tool.method = method
                tool.url = url
                tool.headers = headers
                tool.body_template = body_template
                tool.auth_type = auth_type
                tool.auth_header = auth_header
                tool.auth_prefix = auth_prefix
                tool.response_mapping = response_mapping
                tool.requer_aprovacao = requer_aprovacao
                tool.is_active = is_active
                tool.save()
                messages.success(request, f"Tool '{nome}' atualizada com sucesso.")
            else:
                RestToolConfig.objects.create(
                    tenant=depto.tenant,
                    nome=nome,
                    descricao=descricao,
                    method=method,
                    url=url,
                    headers=headers,
                    body_template=body_template,
                    auth_type=auth_type,
                    auth_header=auth_header,
                    auth_prefix=auth_prefix,
                    response_mapping=response_mapping,
                    requer_aprovacao=requer_aprovacao,
                    is_active=is_active,
                )
                messages.success(request, f"Tool '{nome}' criada com sucesso.")
            return redirect("ferramentas:lista")

    return render(
        request,
        "ferramentas/form.html",
        {"tool": tool, "departamento": depto},
    )


@requerir_supervisor
def ferramenta_detalhe(request, tool_id):
    """Detalhes de uma tool REST."""
    depto = departamento_do(request)
    tool = get_object_or_404(RestToolConfig, pk=tool_id, tenant=depto.tenant)

    return render(
        request,
        "ferramentas/detalhe.html",
        {"tool": tool, "departamento": depto},
    )


@requerir_supervisor
def ferramenta_toggle(request, tool_id):
    """Ativa/desativa uma tool REST."""
    depto = departamento_do(request)
    tool = get_object_or_404(RestToolConfig, pk=tool_id, tenant=depto.tenant)
    tool.is_active = not tool.is_active
    tool.save(update_fields=["is_active"])
    estado = "ativada" if tool.is_active else "desativada"
    messages.success(request, f"Tool '{tool.nome}' {estado}.")
    return redirect("ferramentas:lista")


@requerir_supervisor
def ferramenta_deletar(request, tool_id):
    """Deleta uma tool REST."""
    depto = departamento_do(request)
    tool = get_object_or_404(RestToolConfig, pk=tool_id, tenant=depto.tenant)
    nome = tool.nome
    tool.delete()
    messages.success(request, f"Tool '{nome}' removida com sucesso.")
    return redirect("ferramentas:lista")
