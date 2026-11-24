# TRACE: 008-alta-coesao-baixo-acoplamento | CRUD Tools REST | sha256:b7adbfa1
"""Views de gestão de Tools REST criadas via UI."""

import json

import httpx
from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render

from ferramentas.models import RestToolConfig
from interface_no_code.permissoes_ui import requerir_supervisor, tenant_do
from permissoes.filtro_saida import SaidaBloqueada, requisicao_egress


@requerir_supervisor
def tool_rest_lista(request):
    """Lista de tools REST do tenant."""
    tenant = tenant_do(request)
    tools = RestToolConfig.objects.filter(tenant=tenant)
    return render(
        request,
        "interface_no_code/designer/tool_rest_lista.html",
        {"tools": tools},
    )


@requerir_supervisor
def tool_rest_form(request, tool_id=None):
    """Cria ou edita uma tool REST."""
    tenant = tenant_do(request)
    tool = None
    if tool_id:
        tool = get_object_or_404(RestToolConfig, pk=tool_id, tenant=tenant)

    if request.method == "POST":
        data = request.POST
        try:
            headers = json.loads(data.get("headers", "{}") or "{}")
        except json.JSONDecodeError:
            headers = {}
        try:
            body_template = data.get("body_template", "")
        except Exception:
            body_template = ""

        if tool:
            tool.nome = data["nome"]
            tool.descricao = data.get("descricao", "")
            tool.method = data["method"]
            tool.url = data["url"]
            tool.headers = headers
            tool.body_template = body_template
            tool.auth_type = data.get("auth_type", "none")
            tool.auth_header = data.get("auth_header", "Authorization")
            tool.auth_prefix = data.get("auth_prefix", "Bearer")
            tool.response_mapping = data.get("response_mapping", "")
            tool.requer_aprovacao = data.get("requer_aprovacao") == "on"
            tool.is_active = data.get("is_active") == "on"
            tool.save()
            messages.success(request, "Tool REST atualizada com sucesso.")
        else:
            RestToolConfig.objects.create(
                tenant=tenant,
                nome=data["nome"],
                descricao=data.get("descricao", ""),
                method=data["method"],
                url=data["url"],
                headers=headers,
                body_template=body_template,
                auth_type=data.get("auth_type", "none"),
                auth_header=data.get("auth_header", "Authorization"),
                auth_prefix=data.get("auth_prefix", "Bearer"),
                response_mapping=data.get("response_mapping", ""),
                requer_aprovacao=data.get("requer_aprovacao") == "on",
                is_active=data.get("is_active") == "on",
            )
            messages.success(request, "Tool REST criada com sucesso.")
        return redirect("interface_no_code:tool_rest_lista")

    return render(
        request,
        "interface_no_code/designer/tool_rest_form.html",
        {"tool": tool},
    )


@requerir_supervisor
def tool_rest_testar(request, tool_id):
    """Testa uma tool REST e retorna a resposta."""
    tenant = tenant_do(request)
    tool = get_object_or_404(RestToolConfig, pk=tool_id, tenant=tenant)

    try:
        headers = tool.headers.copy()
        if tool.auth_type == "bearer" and tool.auth_prefix:
            headers[tool.auth_header] = f"{tool.auth_prefix} TEST_KEY"
        elif tool.auth_type == "api_key":
            headers[tool.auth_header] = "TEST_KEY"

        body = None
        if tool.body_template and tool.method in ("POST", "PUT", "PATCH"):
            try:
                body = json.loads(tool.body_template)
            except json.JSONDecodeError:
                body = tool.body_template

        resp = requisicao_egress(
            tool.method,
            tool.url,
            headers=headers,
            json=body if body else None,
            timeout=10,
        )
        return JsonResponse(
            {
                "status": resp.status_code,
                "headers": dict(resp.headers),
                "body": resp.text[:2000],
                "success": 200 <= resp.status_code < 400,
            }
        )
    except SaidaBloqueada as e:
        return JsonResponse({"error": f"Bloqueado pelo filtro de egress: {e}"}, status=403)
    except httpx.TimeoutException:
        return JsonResponse({"error": "Timeout ao conectar no endpoint."}, status=504)
    except httpx.ConnectError as e:
        return JsonResponse({"error": f"Erro de conexão: {str(e)}"}, status=502)
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)


@requerir_supervisor
def tool_rest_excluir(request, tool_id):
    """Exclui uma tool REST."""
    tenant = tenant_do(request)
    tool = get_object_or_404(RestToolConfig, pk=tool_id, tenant=tenant)
    if request.method == "POST":
        tool.delete()
        messages.success(request, "Tool REST excluída.")
        return redirect("interface_no_code:tool_rest_lista")
    return render(request, "interface_no_code/designer/tool_rest_confirmar.html", {"tool": tool})
