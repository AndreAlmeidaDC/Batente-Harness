# TRACE: 008-alta-coesao-baixo-acoplamento | Views do app Ferramentas — gestao de tools REST + biblioteca de tools nativas. | sha256:4286bd1c
"""Views do app Ferramentas — gestao de tools REST + biblioteca de tools nativas."""

import json
import logging

from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render

from interface_no_code.permissoes_ui import departamento_do, requerir_supervisor
from ferramentas.models import RestToolConfig, RaizAutorizada

logger = logging.getLogger(__name__)

# ── Categorias das tools nativas ────────────────────────────────────────────

CATEGORIAS_NATIVAS = {
    "documento": "Documentos (PDF, Excel, Word)",
    "dados": "Dados e Análise",
    "conversao": "Conversão e Formatação",
    "validacao": "Validação",
    "geracao": "Geração de Arquivos",
    "auxilio": "Auxílio Geral",
}

_MAP_CATEGORIA = {
    "validar_cpf_cnpj": "validacao",
    "formatar_cpf_cnpj": "validacao",
    "validar_chave_nfe": "validacao",
    "validar_email": "validacao",
    "formatar_moeda_br": "conversao",
    "converter_data_br": "conversao",
    "converter_csv_excel": "conversao",
    "ler_pdf": "documento",
    "ler_pdf_tabelas": "documento",
    "ler_excel": "documento",
    "ler_docx": "documento",
    "ler_xml_nf_e": "documento",
    "gerar_excel": "geracao",
    "gerar_pdf": "geracao",
    "gerar_docx": "geracao",
    "criar_pptx": "geracao",
    "criar_grafico": "geracao",
    "comprimir_pdf": "geracao",
    "juntar_pdfs": "geracao",
    "dividir_pdf": "geracao",
    "buscar_cep": "auxilio",
    "calcular_dias_uteis": "auxilio",
    "hash_texto": "auxilio",
    "contar_tokens": "auxilio",
    "resumo_texto": "dados",
}


def _obter_schema_caminas(tool_spec) -> list[dict]:
    """Extrai campos do schema Pydantic para exibição."""
    campos = []
    if hasattr(tool_spec.esquema, "model_fields"):
        for nome, field in tool_spec.esquema.model_fields.items():
            campo_tipo = getattr(field.annotation, "__name__", str(field.annotation))
            campos.append(
                {
                    "nome": nome,
                    "tipo": campo_tipo,
                    "obrigatorio": field.is_required(),
                    "default": str(field.default) if field.default is not None else "",
                    "descricao": field.description or "",
                }
            )
    return campos


@requerir_supervisor
def ferramenta_lista(request):
    """Lista de tools REST do departamento + ferramentas nativas + uso por agentes."""
    depto = departamento_do(request)
    busca = request.GET.get("q", "").strip()

    tools = RestToolConfig.objects.filter(tenant=depto.tenant)

    if busca:
        tools = tools.filter(
            Q(nome__icontains=busca) | Q(descricao__icontains=busca) | Q(url__icontains=busca)
        )

    ativas = tools.filter(is_active=True)
    inativas = tools.filter(is_active=False)

    # ── Agentes que usam ferramentas ────────────────────────────────────
    from agente_runtime.models import AgentTemplate
    from ferramentas.toolbus import listar_ferramentas

    agentes = AgentTemplate.objects.filter(department__tenant=depto.tenant)
    # Mapeia tool_name -> [agente1, agente2, ...]
    uso_por_tool: dict[str, list] = {}
    for ag in agentes:
        for tool_name in ag.tool_allowlist or []:
            if tool_name not in uso_por_tool:
                uso_por_tool[tool_name] = []
        # Registra todos de uma vez
        for tool_name in ag.tool_allowlist or []:
            if ag.id not in [a.id for a in uso_por_tool.get(tool_name, [])]:
                uso_por_tool.setdefault(tool_name, []).append(ag)

    # Conta totals para o dashboard
    total_agentes = agentes.count()
    todas_tools = listar_ferramentas()
    total_nativas = len([t for t in todas_tools if t.categoria == "nativo"])
    total_builtins = len([t for t in todas_tools if t.categoria == "builtin"])
    total_rest = tools.count()

    nativas = [t for t in todas_tools if t.categoria == "nativo"]
    builtins = [t for t in todas_tools if t.categoria == "builtin"]

    # Enriquece para template
    def _enriquecer(tool_spec):
        campos = []
        if hasattr(tool_spec.esquema, "model_fields"):
            for nome, field in tool_spec.esquema.model_fields.items():
                campo_tipo = getattr(field.annotation, "__name__", str(field.annotation))
                campos.append(
                    {
                        "nome": nome,
                        "tipo": campo_tipo,
                        "obrigatorio": field.is_required(),
                    }
                )
        # Agentes usando esta tool
        agentes_uso = uso_por_tool.get(tool_spec.nome, [])
        return {
            "spec": tool_spec,
            "nome": tool_spec.nome,
            "descricao": tool_spec.descricao,
            "campos": campos,
            "agentes": agentes_uso,
            "total_uso": len(agentes_uso),
        }

    nativas_enriq = [_enriquecer(t) for t in nativas]
    builtins_enriq = [_enriquecer(t) for t in builtins]

    # Tools REST enriquecidas
    def _enriquecer_rest(tool_obj):
        # O wizard usa UUIDs no allowlist, a equipe usa "rest_{nome}"
        rest_key_uuid = str(tool_obj.id)
        rest_key_nome = f"rest_{tool_obj.nome.lower().replace(' ', '_').replace('-', '_')}"
        agentes_uso = uso_por_tool.get(rest_key_uuid, []) or uso_por_tool.get(rest_key_nome, [])
        return {
            "obj": tool_obj,
            "agentes": agentes_uso,
            "total_uso": len(agentes_uso),
        }

    ativas_enriq = [_enriquecer_rest(t) for t in ativas]
    inativas_enriq = [_enriquecer_rest(t) for t in inativas]

    return render(
        request,
        "ferramentas/lista.html",
        {
            "ativas": ativas_enriq,
            "inativas": inativas_enriq,
            "busca": busca,
            "total": tools.count(),
            "departamento": depto,
            "nativas": nativas_enriq,
            "builtins": builtins_enriq,
            "total_agentes": total_agentes,
            "total_nativas": total_nativas,
            "total_builtins": total_builtins,
            "total_rest": total_rest,
            "departamento_obj": depto,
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


# ── Biblioteca de Ferramentas Nativas ──────────────────────────────────────


@requerir_supervisor
def biblioteca_tools(request):
    """Biblioteca de ferramentas nativas do ToolBus."""
    from ferramentas.toolbus import listar_ferramentas

    busca = request.GET.get("q", "").strip()
    categoria_filter = request.GET.get("categoria", "").strip()

    todas = listar_ferramentas()

    # Filtra por busca
    if busca:
        todas = [
            t
            for t in todas
            if busca.lower() in t.nome.lower() or busca.lower() in t.descricao.lower()
        ]

    # Separa nativas de built-in
    nativas = [t for t in todas if t.categoria == "nativo"]
    builtins = [t for t in todas if t.categoria == "builtin"]

    # Enriquece dados para template
    def _enriquecer(tool_spec):
        cat_key = _MAP_CATEGORIA.get(tool_spec.nome, "auxilio")
        return {
            "spec": tool_spec,
            "nome": tool_spec.nome,
            "descricao": tool_spec.descricao,
            "categoria": cat_key,
            "categoria_label": CATEGORIAS_NATIVAS.get(cat_key, "Outros"),
            "campos": _obter_schema_caminas(tool_spec),
            "requer_aprovacao": tool_spec.requer_aprovacao,
        }

    nativas_enriq = [_enriquecer(t) for t in nativas]
    builtins_enriq = [_enriquecer(t) for t in builtins]

    # Filtro por categoria
    if categoria_filter:
        nativas_enriq = [n for n in nativas_enriq if n["categoria"] == categoria_filter]
        builtins_enriq = [b for b in builtins_enriq if b["categoria"] == categoria_filter]

    return render(
        request,
        "ferramentas/biblioteca.html",
        {
            "nativas": nativas_enriq,
            "builtins": builtins_enriq,
            "total_nativas": len(nativas_enriq),
            "total_builtins": len(builtins_enriq),
            "busca": busca,
            "categorias": CATEGORIAS_NATIVAS,
            "categoria_atual": categoria_filter,
        },
    )


# ── Raízes Autorizadas (ferramentas_os) ─────────────────────────────────────


@requerir_supervisor
def raizes_autorizadas_lista(request):
    """Lista raízes autorizadas do departamento/tenant."""
    depto = departamento_do(request)
    busca = request.GET.get("q", "").strip()

    raizes = RaizAutorizada.objects.filter(tenant=depto.tenant).select_related(
        "department", "criado_por"
    )

    if busca:
        raizes = raizes.filter(Q(caminho_absoluto__icontains=busca) | Q(modo__icontains=busca))

    return render(
        request,
        "ferramentas/raizes_lista.html",
        {"raizes": raizes, "departamento": depto, "busca": busca},
    )


@requerir_supervisor
def raiz_autorizada_criar(request):
    """Cria uma nova raiz autorizada."""
    depto = departamento_do(request)
    from multi_tenant.models import Department

    departamentos = Department.objects.filter(tenant=depto.tenant)

    if request.method == "POST":
        caminho = request.POST.get("caminho_absoluto", "").strip()
        modo = request.POST.get("modo", "leitura")
        departamento_id = request.POST.get("department") or None
        tamanho_max = int(request.POST.get("tamanho_max_arquivo_mb", 50) or 50)
        profundidade_max = int(request.POST.get("profundidade_max", 5) or 5)
        contagem_max = int(request.POST.get("contagem_max_listagem", 1000) or 1000)

        if not caminho:
            messages.error(request, "Caminho absoluto e obrigatorio.")
        elif RaizAutorizada.objects.filter(tenant=depto.tenant, caminho_absoluto=caminho).exists():
            messages.error(request, "Ja existe uma raiz para este caminho.")
        else:
            dept_obj = None
            if departamento_id:
                dept_obj = Department.objects.get(pk=departamento_id, tenant=depto.tenant)
            RaizAutorizada.objects.create(
                tenant=depto.tenant,
                department=dept_obj,
                caminho_absoluto=caminho,
                modo=modo,
                tamanho_max_arquivo_mb=tamanho_max,
                profundidade_max=profundidade_max,
                contagem_max_listagem=contagem_max,
                criado_por=request.user,
            )
            messages.success(request, f"Raiz '{caminho}' criada com sucesso.")
            return redirect("ferramentas:raizes_lista")

    return render(
        request,
        "ferramentas/raiz_form.html",
        {
            "departamento": depto,
            "departamentos": departamentos,
            "modos": RaizAutorizada.MODO_CHOICES,
        },
    )


@requerir_supervisor
def raiz_autorizada_editar(request, raiz_id):
    """Edita uma raiz autorizada existente."""
    depto = departamento_do(request)
    from multi_tenant.models import Department

    raiz = get_object_or_404(RaizAutorizada, pk=raiz_id, tenant=depto.tenant)
    departamentos = Department.objects.filter(tenant=depto.tenant)

    if request.method == "POST":
        raiz.caminho_absoluto = request.POST.get("caminho_absoluto", raiz.caminho_absoluto).strip()
        raiz.modo = request.POST.get("modo", raiz.modo)
        departamento_id = request.POST.get("department") or None
        raiz.department = (
            Department.objects.get(pk=departamento_id, tenant=depto.tenant)
            if departamento_id
            else None
        )
        raiz.tamanho_max_arquivo_mb = int(
            request.POST.get("tamanho_max_arquivo_mb", raiz.tamanho_max_arquivo_mb)
        )
        raiz.profundidade_max = int(request.POST.get("profundidade_max", raiz.profundidade_max))
        raiz.contagem_max_listagem = int(
            request.POST.get("contagem_max_listagem", raiz.contagem_max_listagem)
        )
        raiz.ativo = request.POST.get("ativo") == "on"
        raiz.save()
        messages.success(request, f"Raiz '{raiz.caminho_absoluto}' atualizada.")
        return redirect("ferramentas:raizes_lista")

    return render(
        request,
        "ferramentas/raiz_form.html",
        {
            "departamento": depto,
            "departamentos": departamentos,
            "modos": RaizAutorizada.MODO_CHOICES,
            "raiz": raiz,
        },
    )


@requerir_supervisor
def raiz_autorizada_excluir(request, raiz_id):
    """Exclui uma raiz autorizada."""
    depto = departamento_do(request)
    raiz = get_object_or_404(RaizAutorizada, pk=raiz_id, tenant=depto.tenant)
    if request.method == "POST":
        nome = raiz.caminho_absoluto
        raiz.delete()
        messages.success(request, f"Raiz '{nome}' removida com sucesso.")
        return redirect("ferramentas:raizes_lista")
    return render(
        request,
        "ferramentas/raiz_confirmar_exclusao.html",
        {"raiz": raiz, "departamento": depto},
    )
