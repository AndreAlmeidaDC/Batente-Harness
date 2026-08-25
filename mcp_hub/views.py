"""Views do MCP Hub — gestao de servidores MCP."""

import json
import logging

from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from interface_no_code.permissoes_ui import departamento_do, employee_atual, requerir_supervisor
from mcp_hub.forms import McpAtivarForm, McpForm
from mcp_hub.models import McpActivationLog, McpPreset, McpServerConnector
from mcp_hub.services.credentials import credential_service

logger = logging.getLogger(__name__)

PRESETS_POPULARES = [
    "Google Gmail (Oficial)", "Google Drive (Oficial)", "Google Docs (Oficial)",
    "Google Sheets (Oficial)", "Google Slides (Oficial)", "Google Calendar (Oficial)",
    "Google Chat (Oficial)", "Google People (Oficial)",
    "Microsoft 365 Mail (Oficial)", "Microsoft 365 Calendar (Oficial)",
    "Microsoft 365 User (Oficial)", "Microsoft 365 Copilot Chat (Oficial)",
    "Microsoft Admin Center (Oficial)", "Azure MCP (Oficial)", "Azure DevOps (Oficial)",
    "Outlook", "Notion", "Slack", "Asaas", "HubSpot",
    "Telegram", "WhatsApp (Evolution API)",
    "Brave Search", "Tavily",
    "GitHub", "Jira", "Stripe", "Linear",
]

SEGMENTOS = {
    "escritorio": "Escritorio",
    "financeiro": "Financeiro",
    "crm": "CRM",
    "marketing": "Marketing",
    "gestao": "Gestao",
    "busca": "Busca",
    "codigo": "Codigo",
    "infra": "Infra",
    "dados": "Dados",
    "monitor": "Monitor",
    "fiscal": "Fiscal",
    "juridico": "Juridico",
    "agro": "Agro",
}

_CATEGORIA_PARA_SEGMENTO = {
    "email": "escritorio",
    "docs": "escritorio",
    "financeiro": "financeiro",
    "crm": "crm",
    "messaging": "marketing",
    "gestao": "gestao",
    "busca": "busca",
    "code": "codigo",
    "infra": "infra",
    "dados": "dados",
    "monitor": "monitor",
    "fiscal": "fiscal",
    "juridico": "juridico",
    "agro": "agro",
}


def _identificar_preset_copilot(mensagem, presets_disponiveis):
    """Tenta identificar um preset a partir de mensagem natural via LLM.

    Retorna dict com preset_id e confidence, ou None se nao identificar.
    """
    import os
    if not os.environ.get("HARNESS_DEFAULT_PROVIDER"):
        return None

    nomes = [p.nome for p in presets_disponiveis[:50]]
    prompt = (
        f"O usuario quer conectar uma ferramenta externa. "
        f"Presets disponiveis: {', '.join(nomes)}. "
        f"Mensagem do usuario: '{mensagem}'. "
        f"Retorne APENAS um JSON: {{\"preset\": \"<nome exato>\", \"confidence\": <0.0 a 1.0>}}"
    )

    try:
        from billing_byok.services.roteador_llm import RoteadorLLM
        roteador = RoteadorLLM()
        resposta = roteador.completar(prompt, max_tokens=100, temperature=0.1)
        import json as _json
        dados = _json.loads(resposta.strip().strip("`").removeprefix("json").strip())
        preset_nome = dados.get("preset", "")
        confidence = float(dados.get("confidence", 0))
        if confidence >= 0.7 and preset_nome:
            preset = presets_disponiveis.filter(nome__iexact=preset_nome).first()
            if preset:
                return {"preset_id": str(preset.id), "preset_nome": preset.nome, "confidence": confidence}
    except Exception:
        pass
    return None


def _construir_q_busca(busca):
    """Converte busca em texto livre em Q object OR por palavra."""
    palavras = [w.strip() for w in busca.split() if len(w.strip()) >= 2]
    if not palavras:
        return Q(pk__in=[])
    q = Q()
    for palavra in palavras:
        q |= Q(nome__icontains=palavra)
        q |= Q(descricao__icontains=palavra)
        q |= Q(categoria__icontains=palavra)
    return q


@requerir_supervisor
def mcp_lista(request):
    """Lista de servidores MCP do departamento + presets disponiveis."""
    depto = departamento_do(request)
    busca = request.GET.get("q", "").strip()
    segmento_filter = request.GET.get("segmento", "").strip()
    page_num = request.GET.get("page", 1)

    servidores = McpServerConnector.objects.filter(department=depto)

    presets = McpPreset.objects.filter(is_active=True)

    copilot_result = None
    if busca and len(busca) > 10:
        copilot_result = _identificar_preset_copilot(busca, presets)
        if copilot_result:
            preset_obj = presets.filter(id=copilot_result["preset_id"]).first()
            if preset_obj:
                emp = employee_atual(request)
                McpActivationLog.objects.create(
                    employee=emp,
                    preset=preset_obj,
                    metodo="copilot",
                    message_text=busca,
                )
            presets = presets.filter(id=copilot_result["preset_id"])
        else:
            presets = presets.filter(_construir_q_busca(busca))
    elif busca:
        presets = presets.filter(_construir_q_busca(busca))

    if segmento_filter and segmento_filter in SEGMENTOS:
        categorias_segmento = [
            cat for cat, seg in _CATEGORIA_PARA_SEGMENTO.items()
            if seg == segmento_filter
        ]
        presets = presets.filter(categoria__in=categorias_segmento)

    instalados = set(
        McpServerConnector.objects.filter(
            department=depto, name__in=presets.values_list("nome", flat=True)
        ).values_list("name", flat=True)
    )

    presets_com_segmento = []
    for preset in presets:
        seg_key = _CATEGORIA_PARA_SEGMENTO.get(preset.categoria, "outros")
        seg_label = SEGMENTOS.get(seg_key, seg_key.title())
        presets_com_segmento.append({
            "preset": preset,
            "segmento_key": seg_key,
            "segmento_label": seg_label,
            "instalado": preset.nome in instalados,
        })

    paginator = Paginator(presets_com_segmento, 16)
    page_obj = paginator.get_page(page_num)

    return render(
        request,
        "mcp_hub/mcp_lista.html",
        {
            "servidores": servidores,
            "itens": page_obj,
            "instalados": instalados,
            "departamento": depto,
            "busca": busca,
            "segmentos": SEGMENTOS,
            "segmento_atual": segmento_filter,
            "copilot_result": copilot_result,
            "total": presets.count(),
        },
    )


@requerir_supervisor
def mcp_form(request, mcp_id=None):
    """Cria ou edita um servidor MCP manualmente."""
    depto = departamento_do(request)
    servidor = None
    if mcp_id:
        servidor = get_object_or_404(McpServerConnector, pk=mcp_id, department=depto)

    form = McpForm(request.POST or None, instance=servidor)
    if request.method == "POST" and form.is_valid():
        connector = form.save(commit=False)
        connector.tenant = depto.tenant
        connector.department = depto

        nova_api_key = form.cleaned_data.get("api_key", "")
        if nova_api_key:
            vault_ref = credential_service.salvar_credencial(
                str(depto.tenant_id), connector.name or form.cleaned_data["name"],
                "api_key", nova_api_key,
            )
            connector.api_key_vault_ref = vault_ref
        elif not servidor:
            connector.api_key_vault_ref = ""

        connector.save()
        acao = "atualizado" if servidor else "criado"
        messages.success(request, f"Servidor MCP {acao} com sucesso.")
        return redirect("mcp_hub:mcp_lista")

    return render(
        request,
        "mcp_hub/mcp_form.html",
        {"form": form, "servidor": servidor, "departamento": depto},
    )


@requerir_supervisor
def mcp_instalar_preset(request, preset_id):
    """Instala um preset MCP (sem config_fields) ou redireciona para ativar."""
    depto = departamento_do(request)
    preset = get_object_or_404(McpPreset, pk=preset_id)

    if McpServerConnector.objects.filter(department=depto, name=preset.nome).exists():
        messages.warning(request, f"O MCP '{preset.nome}' ja esta instalado neste departamento.")
        return redirect("mcp_hub:mcp_lista")

    config_fields = preset.config_fields or []
    if config_fields:
        return redirect("mcp_hub:mcp_ativar_preset", preset_id=preset_id)

    connector = McpServerConnector.objects.create(
        tenant=depto.tenant,
        department=depto,
        name=preset.nome,
        transport_type=preset.transport_type,
        command=preset.command,
        args=preset.args,
        endpoint_url=preset.endpoint_url,
        preset_origin=preset,
        is_active=True,
    )
    emp = employee_atual(request)
    McpActivationLog.objects.create(
        employee=emp, preset=preset, connector_id=connector.id, metodo="wizard",
    )
    messages.success(request, f"MCP '{preset.nome}' instalado com sucesso.")
    return redirect("mcp_hub:mcp_lista")


@requerir_supervisor
def mcp_ativar_preset(request, preset_id):
    """Formulario dinamico de ativacao: pede apenas os campos necessarios."""
    depto = departamento_do(request)
    preset = get_object_or_404(McpPreset, pk=preset_id)

    if McpServerConnector.objects.filter(department=depto, name=preset.nome).exists():
        messages.warning(request, f"O MCP '{preset.nome}' ja esta instalado.")
        return redirect("mcp_hub:mcp_lista")

    config_fields = preset.config_fields or []

    if not config_fields:
        McpServerConnector.objects.create(
            tenant=depto.tenant,
            department=depto,
            name=preset.nome,
            transport_type=preset.transport_type,
            command=preset.command,
            args=preset.args,
            endpoint_url=preset.endpoint_url,
            preset_origin=preset,
            is_active=True,
        )
        connector = McpServerConnector.objects.create(
            tenant=depto.tenant,
            department=depto,
            name=preset.nome,
            transport_type=preset.transport_type,
            command=preset.command,
            args=preset.args,
            endpoint_url=preset.endpoint_url,
            preset_origin=preset,
            is_active=True,
        )
        emp = employee_atual(request)
        McpActivationLog.objects.create(
            employee=emp, preset=preset, connector_id=connector.id, metodo="wizard",
        )
        messages.success(request, f"MCP '{preset.nome}' ativado com sucesso!")
        return redirect("mcp_hub:mcp_lista")

    form = McpAtivarForm(config_fields=config_fields, data=request.POST or None)

    if request.method == "POST" and form.is_valid():
        user_config = {}
        vault_refs = {}

        for campo in config_fields:
            valor = form.cleaned_data.get(campo["name"], "")
            if valor:
                if campo.get("type") == "password":
                    vault_ref = credential_service.salvar_credencial(
                        str(depto.tenant_id), preset.nome, campo["name"], valor
                    )
                    vault_refs[campo["name"]] = vault_ref
                else:
                    user_config[campo["name"]] = valor

        # Para presets OAuth (STREAMABLE_HTTP), armazena vault ref composto JSON
        # Para presets com API key simples, armazena um unico vault ref
        if preset.transport_type == "STREAMABLE_HTTP" and vault_refs:
            main_vault_ref = credential_service.salvar_oauth_credentials(
                tenant_id=str(depto.tenant_id),
                preset_nome=preset.nome,
                client_id=form.cleaned_data.get("client_id", ""),
                client_secret=form.cleaned_data.get("client_secret", ""),
                access_token=form.cleaned_data.get("access_token", ""),
                refresh_token=form.cleaned_data.get("refresh_token", ""),
            )
        elif preset.transport_type == "STREAMABLE_HTTP" and not vault_refs:
            # M365: tenant_id e text field, salvar como user_config
            main_vault_ref = ""
        else:
            main_vault_ref = vault_refs.get("api_key", "")

        connector = McpServerConnector.objects.create(
            tenant=depto.tenant,
            department=depto,
            name=preset.nome,
            transport_type=preset.transport_type,
            command=preset.command,
            args=preset.args,
            endpoint_url=preset.endpoint_url,
            user_config=user_config,
            api_key_vault_ref=main_vault_ref,
            preset_origin=preset,
            is_active=True,
        )

        emp = employee_atual(request)
        McpActivationLog.objects.create(
            employee=emp, preset=preset, connector_id=connector.id, metodo="wizard",
        )

        messages.success(
            request,
            f"MCP '{preset.nome}' ativado com sucesso! Teste a conexao no painel.",
        )
        return redirect("mcp_hub:mcp_detalhe", connector_id=connector.id)

    return render(
        request,
        "mcp_hub/mcp_ativar.html",
        {"preset": preset, "form": form, "config_fields": config_fields},
    )


@requerir_supervisor
def mcp_detalhe(request, connector_id):
    """Painel do MCP ativo: status, ferramentas, credenciais mascaradas."""
    depto = departamento_do(request)
    connector = get_object_or_404(McpServerConnector, pk=connector_id, department=depto)

    ferramentas = []
    if connector.health_status == "healthy":
        try:
            from mcp_hub.services.bridge import listar_ferramentas

            ferramentas = listar_ferramentas(connector, tenant_id=str(depto.tenant_id))
        except Exception as exc:  # noqa: BLE001
            logger.warning("Falha ao listar ferramentas: %s", exc)

    credenciais_mascaradas = {}
    if connector.api_key_vault_ref:
        if connector.transport_type == "STREAMABLE_HTTP":
            # OAuth: mostrar campos individuais mascarados
            oauth_creds = credential_service.obter_oauth_credentials(connector.api_key_vault_ref)
            for campo_nome, valor in oauth_creds.items():
                if valor:
                    credenciais_mascaradas[campo_nome] = (
                        f"{valor[:4]}...{valor[-4:]}" if len(valor) > 8 else "***"
                    )
        else:
            credenciais_mascaradas["api_key"] = credential_service.mascarar_credencial(
                connector.api_key_vault_ref
            )

    return render(
        request,
        "mcp_hub/mcp_detalhe.html",
        {
            "connector": connector,
            "ferramentas": ferramentas,
            "credenciais": credenciais_mascaradas,
        },
    )


@require_POST
@requerir_supervisor
def mcp_toggle(request, connector_id):
    """Ativa/desativa um MCP sem perder configuracao."""
    depto = departamento_do(request)
    connector = get_object_or_404(McpServerConnector, pk=connector_id, department=depto)
    connector.is_active = not connector.is_active
    connector.save(update_fields=["is_active"])
    estado = "ativado" if connector.is_active else "desativado"
    emp = employee_atual(request)
    McpActivationLog.objects.create(
        employee=emp, preset=connector.preset_origin, connector_id=connector.id,
        metodo="toggle", message_text=estado,
    )
    messages.success(request, f"MCP '{connector.name}' {estado}.")
    return redirect("mcp_hub:mcp_lista")


@require_POST
@requerir_supervisor
def mcp_desinstalar(request, connector_id):
    """Remove um MCP do departamento (volta para a biblioteca)."""
    depto = departamento_do(request)
    connector = get_object_or_404(McpServerConnector, pk=connector_id, department=depto)
    nome = connector.name
    emp = employee_atual(request)
    McpActivationLog.objects.create(
        employee=emp, preset=connector.preset_origin, connector_id=connector.id,
        metodo="desinstalar", message_text=f"Desinstalado do departamento {depto.name}",
    )
    connector.delete()
    messages.success(request, f"MCP '{nome}' removido do departamento.")
    return redirect("mcp_hub:mcp_lista")


@require_POST
@requerir_supervisor
def mcp_testar_preview(request):
    """Testa uma conexao MCP sem salvar nada (preview antes de criar)."""
    depto = departamento_do(request)
    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, ValueError):
        return JsonResponse({"status": "error", "error": "Dados invalidos."}, status=400)

    transport_type = data.get("transport_type", "")
    endpoint_url = data.get("endpoint_url", "")
    command = data.get("command", "")
    args = data.get("args", [])

    if transport_type == "SSE" and not endpoint_url:
        return JsonResponse({"status": "error", "error": "URL do endpoint obrigatoria para SSE."}, status=400)
    if transport_type == "STDIO" and not command:
        return JsonResponse({"status": "error", "error": "Comando obrigatorio para STDIO."}, status=400)

    if isinstance(args, str):
        try:
            args = json.loads(args) if args.strip() else []
        except (json.JSONDecodeError, ValueError):
            args = [args]

    temp_connector = McpServerConnector(
        tenant=depto.tenant,
        department=depto,
        name="preview_temp",
        transport_type=transport_type,
        command=command,
        args=args,
        endpoint_url=endpoint_url,
        is_active=True,
    )

    try:
        from mcp_hub.services.bridge import McpNaoPermitido, listar_ferramentas

        tools = listar_ferramentas(temp_connector, tenant_id=str(depto.tenant_id))
        return JsonResponse({
            "status": "ok",
            "tools": tools,
            "count": len(tools),
        })
    except McpNaoPermitido as exc:
        return JsonResponse({
            "status": "error",
            "error": f"Plano nao permite MCP externo: {exc}",
        }, status=403)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Teste preview falhou: %s", exc)
        erro_msg = str(exc)
        if "Bad Request" in erro_msg or "400" in erro_msg:
            erro_msg = "Servidor MCP retornou erro. Verifique a URL e as credenciais."
        elif "Connection refused" in erro_msg:
            erro_msg = "Servidor MCP indisponivel. Verifique se esta em execucao."
        elif "Timeout" in erro_msg or "timed out" in erro_msg:
            erro_msg = "Servidor MCP excedeu o tempo limite de resposta."
        elif "SSL" in erro_msg or "TLS" in erro_msg:
            erro_msg = "Erro de certificado SSL/TLS. Verifique o endpoint."
        return JsonResponse({
            "status": "error",
            "error": erro_msg,
        }, status=400)


@require_POST
@requerir_supervisor
def mcp_testar_conexao(request, connector_id):
    """Testa a conexao MCP e retorna JSON (AJAX)."""
    depto = departamento_do(request)
    connector = get_object_or_404(McpServerConnector, pk=connector_id, department=depto)

    try:
        from mcp_hub.services.bridge import McpNaoPermitido, listar_ferramentas

        tools = listar_ferramentas(connector, tenant_id=str(depto.tenant_id))
        connector.health_status = "healthy"
        connector.last_health_check = timezone.now()
        connector.save(update_fields=["health_status", "last_health_check"])
        emp = employee_atual(request)
        McpActivationLog.objects.create(
            employee=emp, preset=connector.preset_origin, connector_id=connector.id,
            metodo="teste", message_text=f"{len(tools)} ferramentas",
        )
        return JsonResponse({
            "status": "ok",
            "tools": tools,
            "count": len(tools),
        })
    except McpNaoPermitido as exc:
        connector.health_status = "error"
        connector.last_health_check = timezone.now()
        connector.save(update_fields=["health_status", "last_health_check"])
        return JsonResponse({
            "status": "error",
            "error": f"Plano nao permite MCP externo: {exc}",
        }, status=403)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Teste de conexao falhou para %s: %s", connector.name, exc)
        connector.health_status = "error"
        connector.last_health_check = timezone.now()
        connector.save(update_fields=["health_status", "last_health_check"])
        erro_msg = str(exc)
        if "Bad Request" in erro_msg or "400" in erro_msg:
            erro_msg = "Servidor MCP retornou erro. Verifique a URL e as credenciais."
        elif "Connection refused" in erro_msg:
            erro_msg = "Servidor MCP indisponivel. Verifique se esta em execucao."
        elif "Timeout" in erro_msg or "timed out" in erro_msg:
            erro_msg = "Servidor MCP excedeu o tempo limite de resposta."
        elif "SSL" in erro_msg or "TLS" in erro_msg:
            erro_msg = "Erro de certificado SSL/TLS. Verifique o endpoint."
        return JsonResponse({
            "status": "error",
            "error": erro_msg,
        }, status=400)


@requerir_supervisor
def mcp_rotacionar_credencial(request, connector_id):
    """Formulario para trocar a API key de um MCP."""
    depto = departamento_do(request)
    connector = get_object_or_404(McpServerConnector, pk=connector_id, department=depto)

    if not connector.api_key_vault_ref:
        messages.error(request, "Este MCP nao possui credencial armazenada no Vault.")
        return redirect("mcp_hub:mcp_detalhe", connector_id=connector_id)

    if request.method == "POST":
        nova_key = request.POST.get("nova_key", "").strip()
        if not nova_key:
            messages.error(request, "Informe a nova chave.")
        else:
            try:
                credential_service.rotacionar_credencial(connector.api_key_vault_ref, nova_key)
                emp = employee_atual(request)
                McpActivationLog.objects.create(
                    employee=emp, preset=connector.preset_origin, connector_id=connector.id,
                    metodo="rotacionar", message_text="credencial atualizada",
                )
                messages.success(request, f"Credencial do MCP '{connector.name}' atualizada.")
            except Exception as exc:  # noqa: BLE001
                messages.error(request, f"Erro ao rotacionar credencial: {exc}")
            return redirect("mcp_hub:mcp_detalhe", connector_id=connector_id)

    return render(
        request,
        "mcp_hub/mcp_rotacionar.html",
        {"connector": connector},
    )
