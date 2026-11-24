# TRACE: 008-alta-coesao-baixo-acoplamento | Views do A2A Hub — marketplace e runtime de conexoes agent↔agent. | sha256:e790d950
"""Views do A2A Hub — marketplace e runtime de conexoes agent↔agent."""

import json
import logging
import time

from django.contrib import messages
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from interface_no_code.permissoes_ui import departamento_do, requerir_supervisor
from permissoes.filtro_saida import validar_egress

from .forms import A2aAgentCardForm
from .models import A2aAgentCard, A2aDelegationLog

logger = logging.getLogger(__name__)


def _sync_politica_a2a(request, tenant, *, endpoints=()):
    """Sincroniza endpoints A2A com o rascunho da Política de IA (best-effort)."""
    try:
        from interface_no_code.services.politica_sync import (
            AVISO_PENDENTE_PUBLICACAO,
            sincronizar_rascunho,
        )

        _rascunho, alterou = sincronizar_rascunho(
            tenant,
            a2a_endpoints=endpoints,
            a2a_habilitar=bool([e for e in endpoints if e]),
        )
    except Exception:
        logger.exception(
            "Falha ao sincronizar A2A com a Política de IA (tenant=%s)", getattr(tenant, "id", None)
        )
        return
    if alterou:
        messages.warning(request, AVISO_PENDENTE_PUBLICACAO)


@requerir_supervisor
def a2a_lista(request):
    """Lista de agentes A2A do departamento."""
    depto = departamento_do(request)
    busca = request.GET.get("q", "").strip()

    cards = A2aAgentCard.objects.filter(tenant=depto.tenant)

    if busca:
        cards = cards.filter(
            Q(nome__icontains=busca)
            | Q(descricao__icontains=busca)
            | Q(provider_org__icontains=busca)
        )

    ativos = cards.filter(is_active=True)
    inativos = cards.filter(is_active=False)

    return render(
        request,
        "a2a_hub/a2a_lista.html",
        {
            "ativos": ativos,
            "inativos": inativos,
            "busca": busca,
            "total": cards.count(),
            "departamento": depto,
        },
    )


@requerir_supervisor
def a2a_form(request, card_id=None):
    """Criar ou editar Agent Card."""
    depto = departamento_do(request)
    card = None
    if card_id:
        card = get_object_or_404(A2aAgentCard, pk=card_id, tenant=depto.tenant)

    if request.method == "POST":
        form = A2aAgentCardForm(request.POST, instance=card)
        if form.is_valid():
            card = form.save(commit=False)
            card.tenant = depto.tenant
            card.department = depto

            skills_raw = form.cleaned_data.get("skills_json", "[]")
            if isinstance(skills_raw, str):
                try:
                    card.skills_json = json.loads(skills_raw)
                except json.JSONDecodeError:
                    card.skills_json = []

            auth_raw = form.cleaned_data.get("auth_config", "{}")
            if isinstance(auth_raw, str):
                try:
                    card.auth_config = json.loads(auth_raw)
                except json.JSONDecodeError:
                    card.auth_config = {}
            if isinstance(card.auth_config, dict):
                card.auth_config.pop("key", None)

            card.save()

            api_key = form.cleaned_data.get("api_key", "")
            if api_key:
                from billing_byok.services.vault import VaultIndisponivel
                from mcp_hub.services.credentials import credential_service

                try:
                    ref = credential_service.salvar_credencial(
                        tenant_id=str(depto.tenant_id),
                        preset_nome=f"a2a_{card.pk}",
                        campo_nome="key",
                        valor=api_key,
                    )
                except (VaultIndisponivel, OSError):
                    logger.exception("Vault indisponivel ao guardar chave A2A | card=%s", card.pk)
                    messages.error(request, "Chave não guardada: vault indisponível.")
                else:
                    card.auth_config = {**(card.auth_config or {}), "vault_ref": ref}
                    card.save(update_fields=["auth_config"])

            _sync_politica_a2a(request, depto.tenant, endpoints=[getattr(card, "endpoint_url", "")])
            messages.success(request, f"Agent Card '{card.nome}' salva com sucesso.")
            return redirect("a2a_hub:a2a_lista")
    else:
        form = A2aAgentCardForm(instance=card)

    return render(
        request,
        "a2a_hub/a2a_form.html",
        {"form": form, "card": card, "departamento": depto},
    )


@requerir_supervisor
def a2a_detalhe(request, card_id):
    """Detalhes de um Agent Card A2A."""
    depto = departamento_do(request)
    card = get_object_or_404(A2aAgentCard, pk=card_id, tenant=depto.tenant)
    logs = A2aDelegationLog.objects.filter(agent_card=card).order_by("-created_at")[:20]

    return render(
        request,
        "a2a_hub/a2a_detalhe.html",
        {"card": card, "logs": logs, "departamento": depto},
    )


@require_POST
@requerir_supervisor
def a2a_toggle(request, card_id):
    """Ativar/desativar Agent Card."""
    depto = departamento_do(request)
    card = get_object_or_404(A2aAgentCard, pk=card_id, tenant=depto.tenant)
    card.is_active = not card.is_active
    card.save(update_fields=["is_active"])
    estado = "ativado" if card.is_active else "desativado"
    messages.success(request, f"Agente '{card.nome}' {estado}.")
    return redirect("a2a_hub:a2a_lista")


@require_POST
@requerir_supervisor
def a2a_testar(request, card_id):
    """Testar conexao com agente A2A."""
    depto = departamento_do(request)
    card = get_object_or_404(A2aAgentCard, pk=card_id, tenant=depto.tenant)

    if not card.endpoint_url:
        return JsonResponse({"status": "error", "message": "Endpoint URL nao configurado."})

    inicio = time.monotonic()
    try:
        import httpx

        # A2A aceita topologia local (LAN/loopback); metadata nunca (T134).
        validar_egress(
            f"{card.endpoint_url.rstrip('/')}/.well-known/agent-card.json",
            permitir_rede_local=True,
        )
        with httpx.Client(timeout=10.0) as client:
            resp = client.get(f"{card.endpoint_url.rstrip('/')}/.well-known/agent-card.json")
            duracao_ms = int((time.monotonic() - inicio) * 1000)

            if resp.status_code == 200:
                card.health_status = "healthy"
                card.save(update_fields=["health_status"])
                logger.info(
                    "[a2a] testar OK | tenant=%s card=%s duracao=%sms",
                    depto.tenant_id,
                    card.nome,
                    duracao_ms,
                )
                return JsonResponse(
                    {
                        "status": "ok",
                        "message": f"Agente respondendo em {duracao_ms}ms",
                        "duration_ms": duracao_ms,
                    }
                )
            else:
                card.health_status = "error"
                card.save(update_fields=["health_status"])
                return JsonResponse(
                    {
                        "status": "error",
                        "message": f"HTTP {resp.status_code}: {resp.text[:200]}",
                    }
                )
    except Exception as exc:
        duracao_ms = int((time.monotonic() - inicio) * 1000)
        card.health_status = "error"
        card.save(update_fields=["health_status"])
        logger.warning(
            "[a2a] testar FALHA | tenant=%s card=%s duracao=%sms erro=%s",
            depto.tenant_id,
            card.nome,
            duracao_ms,
            exc,
        )
        return JsonResponse({"status": "error", "message": f"Erro de conexao: {exc}"})


@requerir_supervisor
def a2a_importar(request):
    """Importar Agent Card de URL externa."""
    depto = departamento_do(request)

    if request.method == "POST":
        url = request.POST.get("card_url", "").strip()
        if not url:
            messages.error(request, "URL e obrigatoria.")
            return redirect("a2a_hub:a2a_importar")

        try:
            import httpx

            # Card externo pode apontar para agente na LAN do PME; metadata
            # e link-local continuam bloqueados (T134).
            validar_egress(url, permitir_rede_local=True)
            with httpx.Client(timeout=10.0) as client:
                resp = client.get(url)
                resp.raise_for_status()
                card_data = resp.json()

            card = A2aAgentCard.objects.create(
                tenant=depto.tenant,
                department=depto,
                nome=card_data.get("name", "Agente Importado"),
                descricao=card_data.get("description", ""),
                card_url=url,
                card_type="externa",
                endpoint_url=(
                    card_data.get("supportedInterfaces", [{}])[0].get("url", "")
                    if card_data.get("supportedInterfaces")
                    else ""
                ),
                skills_json=card_data.get("skills", []),
                provider_org=card_data.get("provider", {}).get("organization", ""),
                provider_url=card_data.get("provider", {}).get("url", ""),
                version=card_data.get("version", "1.0"),
                capabilities=card_data.get("capabilities", {}),
            )

            _sync_politica_a2a(request, depto.tenant, endpoints=[getattr(card, "endpoint_url", "")])
            messages.success(
                request,
                f"Agent Card '{card.nome}' importada com sucesso ({len(card.skills_json)} skills).",
            )
            return redirect("a2a_hub:a2a_detalhe", card_id=card.id)

        except Exception as exc:
            messages.error(request, f"Falha ao importar: {exc}")
            return redirect("a2a_hub:a2a_importar")

    return render(request, "a2a_hub/a2a_importar.html", {"departamento": depto})
