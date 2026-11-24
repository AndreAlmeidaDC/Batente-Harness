# TRACE: 008-alta-coesao-baixo-acoplamento | Views do agent_designer — criação, edição e gerenciamento de agentes. | sha256:90e5835c
"""Views do agent_designer — criação, edição e gerenciamento de agentes."""

import logging

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from agente_runtime.models import AgentTemplate
from interface_no_code.permissoes_ui import (
    requerir_supervisor,
    scoped_templates,
    tenant_do,
)
from multi_tenant.models import Department, Employee

logger = logging.getLogger(__name__)


def _sync_politica_atribuicoes_agente(request, tenant, *, mcp_ids=(), skill_ids=(), plugin_ids=()):
    """Sincroniza atribuições do agente com o rascunho da Política de IA (best-effort)."""
    try:
        from interface_no_code.services.politica_sync import (
            AVISO_PENDENTE_PUBLICACAO,
            presets_de_conectores,
            sincronizar_rascunho,
        )

        _rascunho, alterou = sincronizar_rascunho(
            tenant,
            mcp_preset_ids=presets_de_conectores(mcp_ids),
            mcp_habilitar=bool(mcp_ids),
            skills_ids=skill_ids,
            skills_habilitar=bool(skill_ids),
            plugins_ids=plugin_ids,
            plugins_habilitar=bool(plugin_ids),
        )
    except Exception:
        logger.exception(
            "Falha ao sincronizar atribuições do agente com a Política de IA (tenant=%s)",
            getattr(tenant, "id", None),
        )
        return
    if alterou:
        messages.warning(request, AVISO_PENDENTE_PUBLICACAO)


@login_required
@require_http_methods(["GET"])
def designer_list(request):
    """Lista de agentes do tenant."""
    tenant = getattr(request, "tenant", None)
    if tenant is None:
        return render(request, "interface_no_code/erro_tenant.html", status=403)

    templates = AgentTemplate.objects.filter(department__tenant=tenant).select_related(
        "department", "model_config"
    )
    funcionarios = (
        Employee.objects.filter(department__tenant=tenant)
        .select_related("user", "department")
        .order_by("department__name", "user__first_name")
    )
    departamentos = Department.objects.filter(tenant=tenant).order_by("name")
    return render(
        request,
        "agent_designer/designer.html",
        {
            "templates": templates,
            "funcionarios": funcionarios,
            "departamentos": departamentos,
        },
    )


@login_required
def criar_agente_wizard(request):
    """Wizard para criar um agente humanizado."""
    tenant = getattr(request, "tenant", None)
    if tenant is None:
        return render(request, "interface_no_code/erro_tenant.html", status=403)

    employee = request.user.employee
    departamentos = Department.objects.filter(tenant=tenant)
    employees = Employee.objects.filter(department__tenant=tenant)
    from ferramentas.models import RestToolConfig
    from ferramentas.toolbus import listar_ferramentas
    from mcp_hub.models import McpServerConnector
    from plugin.models import PluginActivation

    ferramentas = McpServerConnector.objects.filter(tenant=tenant, is_active=True)
    rest_tools = RestToolConfig.objects.filter(tenant=tenant, is_active=True)
    plugin_activations = PluginActivation.objects.filter(
        department__tenant=tenant, is_active=True
    ).select_related("preset_origin")
    from skills.views import scoped_skills

    skills = scoped_skills(request).order_by("categoria", "nome")
    from billing_byok.models import TenantModelConfig

    llm_configs = TenantModelConfig.objects.filter(tenant=tenant)

    # Ferramentas nativas (opcionais — o usuario seleciona)
    nativas_tools = [t for t in listar_ferramentas() if t.categoria == "nativo"]

    if request.method == "POST":
        nome = request.POST.get("nome", "").strip()
        if not nome:
            messages.error(request, "Informe o nome do agente.")
            return redirect("interface_no_code:criar_agente_wizard")

        cargo = request.POST.get("cargo", "").strip()
        objetivos = request.POST.get("objetivos", "").strip()
        department_id = request.POST.get("department_id", "")
        dono_id = request.POST.get("employee_id", "")

        departamento = employee.department
        if department_id:
            departamento = (
                Department.objects.filter(tenant=tenant, pk=department_id).first() or departamento
            )

        dono = None
        if dono_id:
            dono = Employee.objects.filter(department__tenant=tenant, pk=dono_id).first()

        # Hiperparametros
        temperature = float(request.POST.get("temperature", 0.7))
        top_p = float(request.POST.get("top_p", 1.0))
        top_k = int(request.POST.get("top_k", 0))
        max_tokens = int(request.POST.get("max_tokens", 4096))
        frequency_penalty = float(request.POST.get("frequency_penalty", 0.0))
        presence_penalty = float(request.POST.get("presence_penalty", 0.0))

        # DNA da personalidade + amostra de voz -> persona_prompt
        dna_formal = request.POST.get("dna_formal", "70")
        dna_analitico = request.POST.get("dna_analitico", "40")
        dna_direto = request.POST.get("dna_direto", "85")
        amostra_voz = request.POST.get("amostra_voz", "").strip()

        persona_parts = []
        formal = int(dna_formal) if dna_formal.isdigit() else 70
        analitico = int(dna_analitico) if dna_analitico.isdigit() else 40
        direto = int(dna_direto) if dna_direto.isdigit() else 85

        if formal >= 70:
            persona_parts.append("Voce usa linguagem formal e profissional.")
        elif formal <= 30:
            persona_parts.append("Voce usa linguagem casual e amigavel.")
        else:
            persona_parts.append("Voce usa linguagem semi-formal, acessivel mas profissional.")

        if analitico >= 70:
            persona_parts.append("Voce e analitico, orientado a dados e fatos.")
        elif analitico <= 30:
            persona_parts.append("Voce e criativo, imaginativo e inovador.")
        else:
            persona_parts.append("Voce equilibra analise e criatividade.")

        if direto >= 70:
            persona_parts.append("Voce e direto e objetivo nas respostas.")
        elif direto <= 30:
            persona_parts.append("Voce e empatico e atencioso nas interacoes.")
        else:
            persona_parts.append("Voce e equilibrado entre direto e empatico.")

        if amostra_voz:
            persona_parts.append(f"\nExemplos do seu estilo de comunicacao:\n{amostra_voz}")

        persona_manual = request.POST.get("persona_prompt", "").strip()
        if persona_manual:
            persona_parts.append(persona_manual)

        persona = "\n".join(persona_parts)

        # Ferramentas permitidas — normalizar para nomes
        # Checkbox envia: nomes de nativas + UUIDs de REST
        raw_tools = request.POST.getlist("tool_allowlist")
        tool_allowlist = []
        # Index de REST tools por UUID para converter para "rest_{nome}"
        rest_index = {str(rt.id): rt for rt in rest_tools}
        for val in raw_tools:
            if val in rest_index:
                rt = rest_index[val]
                rest_key = f"rest_{rt.nome.lower().replace(' ', '_').replace('-', '_')}"
                if rest_key not in tool_allowlist:
                    tool_allowlist.append(rest_key)
            elif val not in tool_allowlist:
                tool_allowlist.append(val)

        # Conhecimento do agente
        rag_camadas = request.POST.getlist("rag_camadas")
        skill_markdown_file = request.POST.get("skill_markdown_file", "").strip()
        blueprint = request.POST.get("blueprint", "react_loop")

        # Modelo LLM
        model_config_id = request.POST.get("model_config_id", "")
        model_config = None
        if model_config_id:
            model_config = TenantModelConfig.objects.filter(
                tenant=tenant, pk=model_config_id
            ).first()

        # Gestor (sub-agente)
        agente_gestor_id = request.POST.get("agente_gestor_id", "")
        agente_gestor = None
        if agente_gestor_id:
            agente_gestor = AgentTemplate.objects.filter(
                department__tenant=tenant, pk=agente_gestor_id
            ).first()

        template = AgentTemplate.objects.create(
            department=departamento,
            name=nome,
            role=cargo,
            objetivos=objetivos,
            employee=dono,
            agente_gestor=agente_gestor,
            persona_prompt=persona,
            tool_allowlist=tool_allowlist,
            rag_camadas=rag_camadas,
            skill_markdown_file=skill_markdown_file,
            blueprint=blueprint,
            model_config=model_config,
            created_by=employee,
            life_status="RASCUNHO",
            temperature=temperature,
            top_p=top_p,
            top_k=top_k,
            max_tokens=max_tokens,
            frequency_penalty=frequency_penalty,
            presence_penalty=presence_penalty,
        )

        # Se marcado como Gestor, definir como supervisor do departamento
        is_gestor = request.POST.get("is_gestor") == "true"
        if is_gestor and departamento:
            departamento.supervisor_agent = template
            departamento.save(update_fields=["supervisor_agent"])

        # Vincular MCP servers selecionados (apenas do tenant)
        mcp_ids = request.POST.getlist("mcp_servers")
        if mcp_ids:
            mcp_validos = McpServerConnector.objects.filter(
                pk__in=mcp_ids, tenant=tenant
            ).values_list("pk", flat=True)
            template.mcp_servers.set(mcp_validos)

        # Vincular plugins selecionados (apenas do tenant)
        plugin_ids = request.POST.getlist("plugins")
        if plugin_ids:
            plugins_validos = PluginActivation.objects.filter(
                pk__in=plugin_ids, department__tenant=tenant
            ).values_list("pk", flat=True)
            template.plugins.set(plugins_validos)

        # Vincular skills selecionadas (apenas do escopo do usuário)
        # `AgentSkill` também é usado no _sync_politica_atribuicoes_agente
        # abaixo (mesmo sem skills no POST), então o import fica fora do `if`.
        from skills.models import AgentSkill

        skill_ids = request.POST.getlist("skills")
        if skill_ids:
            from skills.views import scoped_skills

            skills_validas = (
                scoped_skills(request).filter(pk__in=skill_ids).values_list("pk", flat=True)
            )
            for skill_id in skills_validas:
                AgentSkill.objects.create(
                    agent_template=template,
                    skill_id=skill_id,
                    ativa=True,
                )

        # Kit Harness: compliance e segurança (LGPD, observabilidade, verificação)
        from interface_no_code.services.equipe_kit import aplicar_kit_harness

        aplicar_kit_harness(template)

        _sync_politica_atribuicoes_agente(
            request,
            tenant,
            mcp_ids=list(template.mcp_servers.values_list("pk", flat=True)),
            skill_ids=list(
                AgentSkill.objects.filter(agent_template=template).values_list(
                    "skill_id", flat=True
                )
            ),
            plugin_ids=list(template.plugins.values_list("pk", flat=True)),
        )

        if is_gestor:
            messages.success(request, f"Agente '{nome}' criado como Gestor de Setor.")
        else:
            messages.success(request, f"Agente '{nome}' criado como rascunho.")
        return redirect("interface_no_code:designer")

    agentes_gestores = AgentTemplate.objects.filter(department__tenant=tenant).order_by("name")
    return render(
        request,
        "agent_designer/wizard_novo_agente.html",
        {
            "departamentos": departamentos,
            "employees": employees,
            "ferramentas": ferramentas,
            "skills": skills,
            "rest_tools": rest_tools,
            "nativas_tools": nativas_tools,
            "llm_configs": llm_configs,
            "plugin_activations": plugin_activations,
            "agentes_gestores": agentes_gestores,
        },
    )


@requerir_supervisor
def editar_agente(request, template_id):
    """Edita agente humanizado: DNA, voz, departamento, modelo, hiperparametros, MCP e skills."""
    tenant = tenant_do(request)
    template = get_object_or_404(scoped_templates(request), pk=template_id)

    departamentos = Department.objects.filter(tenant=tenant)
    employees = Employee.objects.filter(department__tenant=tenant)
    from ferramentas.models import RestToolConfig
    from ferramentas.toolbus import listar_ferramentas
    from mcp_hub.models import McpServerConnector
    from plugin.models import PluginActivation

    ferramentas = McpServerConnector.objects.filter(tenant=tenant, is_active=True)
    rest_tools = RestToolConfig.objects.filter(tenant=tenant, is_active=True)
    plugin_activations = PluginActivation.objects.filter(
        department__tenant=tenant, is_active=True
    ).select_related("preset_origin")
    from skills.views import scoped_skills

    skills = scoped_skills(request).order_by("categoria", "nome")
    from billing_byok.models import TenantModelConfig

    llm_configs = TenantModelConfig.objects.filter(tenant=tenant)

    # Ferramentas nativas (opcionais — o usuario seleciona)
    nativas_tools = [t for t in listar_ferramentas() if t.categoria == "nativo"]

    from skills.models import AgentSkill

    mcp_server_ids = set(template.mcp_servers.values_list("id", flat=True))
    skill_ids = set(
        AgentSkill.objects.filter(agent_template=template, ativa=True).values_list(
            "skill_id", flat=True
        )
    )
    plugin_ids = set(template.plugins.values_list("id", flat=True))

    # Extrair DNA dos sliders a partir do persona_prompt
    dna_formal = 70
    dna_analitico = 40
    dna_direto = 85
    amostra_voz = ""
    persona = template.persona_prompt or ""
    if "linguagem formal" in persona.lower():
        dna_formal = 90
    elif "linguagem casual" in persona.lower():
        dna_formal = 10
    elif "semi-formal" in persona.lower():
        dna_formal = 50

    if "analitico" in persona.lower():
        dna_analitico = 85
    elif "criativo" in persona.lower():
        dna_analitico = 15
    elif "equilibra analise" in persona.lower():
        dna_analitico = 50

    if "direto e objetivo" in persona.lower():
        dna_direto = 90
    elif "empatico" in persona.lower():
        dna_direto = 10
    elif "equilibrado entre direto" in persona.lower():
        dna_direto = 50

    if "Exemplos do seu estilo de comunicacao:" in persona:
        parts = persona.split("Exemplos do seu estilo de comunicacao:")
        if len(parts) > 1:
            amostra_voz = parts[1].strip()

    # Converter tool_allowlist (que pode conter UUIDs legados) para nomes
    raw_allowlist = template.tool_allowlist or []
    rest_index_edit = {str(rt.id): rt for rt in rest_tools}
    tool_allowlist_names = set()
    for val in raw_allowlist:
        if val in rest_index_edit:
            rt = rest_index_edit[val]
            tool_allowlist_names.add(f"rest_{rt.nome.lower().replace(' ', '_').replace('-', '_')}")
        else:
            tool_allowlist_names.add(val)
    rag_camadas = template.rag_camadas or []

    if request.method == "POST":
        nome = request.POST.get("nome", "").strip()
        if not nome:
            messages.error(request, "Informe o nome do agente.")
            return redirect("interface_no_code:editar_agente", template_id=template.id)

        cargo = request.POST.get("cargo", "").strip()
        objetivos = request.POST.get("objetivos", "").strip()
        department_id = request.POST.get("department_id", "")
        dono_id = request.POST.get("employee_id", "")

        departamento = template.department
        if department_id:
            departamento = (
                Department.objects.filter(tenant=tenant, pk=department_id).first() or departamento
            )

        dono = template.employee
        if dono_id:
            dono = Employee.objects.filter(department__tenant=tenant, pk=dono_id).first()

        # Hiperparametros
        temperature = float(request.POST.get("temperature", 0.7))
        top_p = float(request.POST.get("top_p", 1.0))
        top_k = int(request.POST.get("top_k", 0))
        max_tokens = int(request.POST.get("max_tokens", 4096))
        frequency_penalty = float(request.POST.get("frequency_penalty", 0.0))
        presence_penalty = float(request.POST.get("presence_penalty", 0.0))

        # DNA + voz -> persona_prompt
        dna_formal_new = request.POST.get("dna_formal", "70")
        dna_analitico_new = request.POST.get("dna_analitico", "40")
        dna_direto_new = request.POST.get("dna_direto", "85")
        amostra_voz_new = request.POST.get("amostra_voz", "").strip()

        persona_parts = []
        formal = int(dna_formal_new) if dna_formal_new.isdigit() else 70
        analitico = int(dna_analitico_new) if dna_analitico_new.isdigit() else 40
        direto = int(dna_direto_new) if dna_direto_new.isdigit() else 85

        if formal >= 70:
            persona_parts.append("Voce usa linguagem formal e profissional.")
        elif formal <= 30:
            persona_parts.append("Voce usa linguagem casual e amigavel.")
        else:
            persona_parts.append("Voce usa linguagem semi-formal, acessivel mas profissional.")

        if analitico >= 70:
            persona_parts.append("Voce e analitico, orientado a dados e fatos.")
        elif analitico <= 30:
            persona_parts.append("Voce e criativo, imaginativo e inovador.")
        else:
            persona_parts.append("Voce equilibra analise e criatividade.")

        if direto >= 70:
            persona_parts.append("Voce e direto e objetivo nas respostas.")
        elif direto <= 30:
            persona_parts.append("Voce e empatico e atencioso nas interacoes.")
        else:
            persona_parts.append("Voce e equilibrado entre direto e empatico.")

        if amostra_voz_new:
            persona_parts.append(f"\nExemplos do seu estilo de comunicacao:\n{amostra_voz_new}")

        persona_manual = request.POST.get("persona_prompt", "").strip()
        if persona_manual:
            persona_parts.append(persona_manual)

        persona = "\n".join(persona_parts)

        # Ferramentas permitidas — normalizar para nomes
        raw_tools = request.POST.getlist("tool_allowlist")
        tool_allowlist = []
        rest_index_post = {str(rt.id): rt for rt in rest_tools}
        for val in raw_tools:
            if val in rest_index_post:
                rt = rest_index_post[val]
                rest_key = f"rest_{rt.nome.lower().replace(' ', '_').replace('-', '_')}"
                if rest_key not in tool_allowlist:
                    tool_allowlist.append(rest_key)
            elif val not in tool_allowlist:
                tool_allowlist.append(val)

        # Conhecimento
        rag_camadas = request.POST.getlist("rag_camadas")
        skill_markdown_file = request.POST.get("skill_markdown_file", "").strip()
        blueprint = request.POST.get("blueprint", "react_loop")

        # Modelo LLM
        model_config_id = request.POST.get("model_config_id", "")
        model_config = template.model_config
        if model_config_id:
            model_config = TenantModelConfig.objects.filter(
                tenant=tenant, pk=model_config_id
            ).first()

        # Gestor (sub-agente)
        agente_gestor_id = request.POST.get("agente_gestor_id", "")
        agente_gestor = template.agente_gestor
        if agente_gestor_id:
            agente_gestor = (
                AgentTemplate.objects.filter(department__tenant=tenant, pk=agente_gestor_id)
                .exclude(pk=template.pk)
                .first()
            )
        elif "agente_gestor_id" in request.POST:
            agente_gestor = None

        # Atualizar template
        template.name = nome
        template.role = cargo
        template.objetivos = objetivos
        template.department = departamento
        template.employee = dono
        template.agente_gestor = agente_gestor
        template.persona_prompt = persona
        template.tool_allowlist = tool_allowlist
        template.rag_camadas = rag_camadas
        template.skill_markdown_file = skill_markdown_file
        template.blueprint = blueprint
        template.model_config = model_config
        template.temperature = temperature
        template.top_p = top_p
        template.top_k = top_k
        template.max_tokens = max_tokens
        template.frequency_penalty = frequency_penalty
        template.presence_penalty = presence_penalty
        template.save()

        # MCP servers (apenas do tenant)
        mcp_novos = request.POST.getlist("mcp_servers")
        mcp_validos_edit = McpServerConnector.objects.filter(
            pk__in=mcp_novos, tenant=tenant
        ).values_list("pk", flat=True)
        template.mcp_servers.set(mcp_validos_edit)

        # Plugins (apenas do tenant)
        plugins_novos = request.POST.getlist("plugins")
        plugins_validos_edit = PluginActivation.objects.filter(
            pk__in=plugins_novos, department__tenant=tenant
        ).values_list("pk", flat=True)
        template.plugins.set(plugins_validos_edit)

        # Skills (apenas do escopo do usuário)
        skills_novas = request.POST.getlist("skills")
        AgentSkill.objects.filter(agent_template=template).delete()
        from skills.views import scoped_skills

        skills_validas_edit = (
            scoped_skills(request).filter(pk__in=skills_novas).values_list("pk", flat=True)
        )
        for skill_id in skills_validas_edit:
            AgentSkill.objects.create(
                agent_template=template,
                skill_id=skill_id,
                ativa=True,
            )

        _sync_politica_atribuicoes_agente(
            request,
            tenant,
            mcp_ids=list(template.mcp_servers.values_list("pk", flat=True)),
            skill_ids=list(
                AgentSkill.objects.filter(agent_template=template).values_list(
                    "skill_id", flat=True
                )
            ),
            plugin_ids=list(template.plugins.values_list("pk", flat=True)),
        )

        messages.success(request, f"Agente '{nome}' atualizado.")
        return redirect("interface_no_code:designer")

    agentes_gestores = (
        AgentTemplate.objects.filter(department__tenant=tenant)
        .exclude(pk=template.pk)
        .order_by("name")
    )

    return render(
        request,
        "agent_designer/editar_agente.html",
        {
            "template": template,
            "departamentos": departamentos,
            "employees": employees,
            "ferramentas": ferramentas,
            "skills": skills,
            "rest_tools": rest_tools,
            "llm_configs": llm_configs,
            "mcp_server_ids": mcp_server_ids,
            "skill_ids": skill_ids,
            "plugin_ids": plugin_ids,
            "plugin_activations": plugin_activations,
            "tool_allowlist_names": tool_allowlist_names,
            "nativas_tools": nativas_tools,
            "rag_camadas": rag_camadas,
            "dna_formal": dna_formal,
            "dna_analitico": dna_analitico,
            "dna_direto": dna_direto,
            "amostra_voz": amostra_voz,
            "agentes_gestores": agentes_gestores,
        },
    )


@requerir_supervisor
@require_http_methods(["POST"])
def compilar_skill(request, template_id):
    """Compila o SKILL.md do designer em um AgentSpec validado e o persiste."""
    from agente_runtime.especificacao.skill_parser import SkillInvalida, parsear_skill
    from skills.business import persistir_compilacao

    template = get_object_or_404(scoped_templates(request), pk=template_id)
    skill_markdown = request.POST.get("skill_markdown", "").strip()
    if not skill_markdown:
        messages.error(request, "SKILL.md vazio.")
        return redirect("interface_no_code:designer")

    try:
        spec = parsear_skill(_caminho_temporario(skill_markdown))
    except SkillInvalida as exc:
        messages.error(request, f"SKILL.md invalido: {exc}")
        return redirect("interface_no_code:designer")

    persistir_compilacao(template, spec)
    messages.success(request, f"SKILL '{spec.nome}' compilado e validado ({spec.blueprint}).")
    return redirect("interface_no_code:designer")


def _caminho_temporario(texto: str):
    """Converte o markdown do formulario em um Path temporario para o parser."""
    import tempfile
    from pathlib import Path

    arquivo = tempfile.NamedTemporaryFile("w", suffix=".md", encoding="utf-8", delete=False)
    arquivo.write(texto)
    arquivo.close()
    return Path(arquivo.name)


@requerir_supervisor
def status_agente(request, template_id, acao):
    """Transicao de ciclo de vida: ativar / pausar / desativar."""
    template = get_object_or_404(scoped_templates(request), pk=template_id)
    transicoes = {
        "ativar": template.ativar,
        "pausar": template.pausar,
        "desativar": template.desativar,
    }
    if acao not in transicoes:
        messages.error(request, "Acao invalida.")
        return redirect("interface_no_code:designer")
    transicoes[acao]()
    messages.success(request, f"Agente '{template.name}' {acao.lower()}.")
    return redirect("interface_no_code:designer")
