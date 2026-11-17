# TRACE: 008-alta-coesao-baixo-acoplamento | Views de conformidade LGPD: acesso, correção, eliminação, portabilidade. | sha256:2edd138a
# TRACE: 008-alta-coesao-baixo-acoplamento | Views LGPD — direitos do titular (Art. 18). | sha256:placeholder
"""Views de conformidade LGPD: acesso, correção, eliminação, portabilidade.

Expõe os direitos do titular (Art. 18 da LGPD) através de endpoints HTTP
simples, escopados ao tenant do usuário autenticado. Toda operação exige
autenticação e validação de tenant (TenantGatekeeperMiddleware).
"""

from __future__ import annotations

import json
import logging
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_http_methods
from multi_tenant.models import Tenant

from observabilidade.compliance import (
    exportar_dados,
    gerar_dpia,
    limpar_retidos,
)

logger = logging.getLogger(__name__)


def _tenant_do_usuario(request) -> Tenant:
    """Retorna o tenant do usuário autenticado ou levanta 403."""
    tenant = getattr(request, "tenant", None)
    if tenant is None:
        from django.http import Http404

        raise Http404("Tenant não encontrado para este usuário.")
    return tenant


@login_required
@require_http_methods(["GET"])
def confirma_tratamento(request):
    """Art. 18, I — Confirmação de tratamento de dados pessoais."""
    tenant = _tenant_do_usuario(request)
    dados = exportar_dados(str(tenant.id))
    tem_dados = bool(
        dados.get("trace_events") or dados.get("custos") or dados.get("security_events")
    )
    return JsonResponse(
        {
            "tenant_id": str(tenant.id),
            "tratamento_ativo": tem_dados,
            "mensagem": (
                "Seus dados estão sendo processados para observabilidade de IA."
                if tem_dados
                else "Não encontramos registros de tratamento para este tenant."
            ),
        }
    )


@login_required
@require_http_methods(["GET"])
def exportar_dados_view(request):
    """Art. 18, II e V — Acesso e portabilidade dos dados (JSON/CSV)."""
    tenant = _tenant_do_usuario(request)
    dados = exportar_dados(str(tenant.id))
    return JsonResponse(dados, json_dumps_params={"ensure_ascii": False})


@login_required
@require_http_methods(["GET"])
def gerar_dpia_view(request):
    """Art. 26 LGPD / Art. 8º PL 2338 — Relatório de Impacto (DPIA)."""
    tenant = _tenant_do_usuario(request)
    dpia = gerar_dpia(str(tenant.id))
    return JsonResponse(dpia, json_dumps_params={"ensure_ascii": False})


@login_required
@require_http_methods(["POST"])
def eliminar_dados_view(request):
    """Art. 18, VI e Art. 15 — Eliminação de dados do titular (irreversível)."""
    tenant = _tenant_do_usuario(request)
    limpar_retidos(str(tenant.id), dry_run=False)
    logger.info(
        "Eliminação de dados executada para tenant %s pelo usuário %s",
        str(tenant.id)[:8],
        request.user.username,
    )
    return JsonResponse({"status": "ok", "mensagem": "Todos os dados do tenant foram eliminados."})


@login_required
@require_http_methods(["GET", "POST"])
def correcao_dados(request):
    """Art. 18, III — Correção de dados pessoais.

    GET: exibe o formulário de solicitação de correção.
    POST: registra a solicitação de correção (via ticket/admin).
    """
    tenant = _tenant_do_usuario(request)
    if request.method == "POST":
        # Em produção, aqui poderia criar um ticket no sistema de suporte
        # ou notificar o DPO. Por enquanto, registra a solicitação.
        logger.info("Solicitação de correção de dados para tenant %s", str(tenant.id)[:8])
        return JsonResponse(
            {
                "status": "solicitacao_registrada",
                "mensagem": "Sua solicitação de correção foi registrada e será analisada pelo DPO.",
            }
        )
    return render(request, "interface_no_code/compliance/correcao.html", {"tenant": tenant})


@login_required
@require_http_methods(["GET"])
def portal_titular(request):
    """Portal de direitos do titular (menu LGPD)."""
    tenant = _tenant_do_usuario(request)
    dados = exportar_dados(str(tenant.id))
    return render(
        request,
        "interface_no_code/compliance/portal.html",
        {
            "tenant": tenant,
            "tem_dados": bool(
                dados.get("trace_events") or dados.get("custos") or dados.get("security_events")
            ),
            "total_eventos": len(dados.get("trace_events", [])),
        },
    )
