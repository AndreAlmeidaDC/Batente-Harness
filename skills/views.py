# TRACE: 008-alta-coesao-baixo-acoplamento | Views CRUD para skills reutilizáveis do catálogo. | sha256:6fa991e7
"""Views CRUD para skills reutilizáveis do catálogo."""

import zipfile
from pathlib import Path

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from interface_no_code.permissoes_ui import (
    employee_atual,
    requerir_supervisor,
    scoped_templates,
    tenant_do,
)
from skills.analyzer import analisar_skill
from skills.models import AgentSkill, Skill, SkillAuditEvent, SkillBundle, SkillVersion


def _sync_politica_skill(request, tenant, skill):
    """Sincroniza skill criada/importada com o rascunho da Política de IA (best-effort)."""
    if tenant is None or skill is None:
        return
    try:
        from interface_no_code.services.politica_sync import (
            AVISO_PENDENTE_PUBLICACAO,
            sincronizar_rascunho,
        )

        _rascunho, alterou = sincronizar_rascunho(
            tenant,
            skills_ids=[str(skill.id)],
            skills_habilitar=True,
        )
    except Exception:
        import logging as _logging

        _logging.getLogger(__name__).exception(
            "Falha ao sincronizar skill com a Política de IA (tenant=%s)",
            getattr(tenant, "id", None),
        )
        return
    if alterou:
        messages.warning(request, AVISO_PENDENTE_PUBLICACAO)


def scoped_skills(request):
    """Skills visíveis: empresa (todas) + depto do usuário."""
    tenant = tenant_do(request)
    if tenant is None:
        return Skill.objects.none()
    emp = employee_atual(request)
    if emp and emp.is_tenant_admin:
        return Skill.objects.filter(tenant=tenant)
    return Skill.objects.filter(
        tenant=tenant,
    ).filter(models_depto_null_or_dept_atribuido(tenant, emp))


def models_depto_null_or_dept_atribuido(tenant, emp):
    """Q-object: department=null OU department=do employee."""
    from django.db.models import Q

    if emp and emp.department:
        return Q(department__isnull=True) | Q(department=emp.department)
    return Q(department__isnull=True)


def _log_audit(skill_id, action, employee=None, agent_template_id=None, before=None, after=None):
    SkillAuditEvent.objects.create(
        skill_id=skill_id,
        agent_template_id=agent_template_id,
        action=action,
        before_snapshot=before or {},
        after_snapshot=after or {},
        employee=employee,
    )


def _bloqueio_politica_skill(
    tenant, skill_markdown: str, dependencias: list[str] | None = None
) -> str | None:
    """Retorna o motivo de bloqueio da Política de IA ou None (permitido).

    Fail-closed: sem política ativa com skills habilitadas, criação e
    importação são bloqueadas. Import local evita ciclo views ↔ grafo.
    """
    if tenant is None:
        # Contexto de plataforma (sem tenant): não há política a aplicar.
        return None

    from agente_runtime.grafo.politica_guardrails import (
        carregar_politica_tenant,
        verificar_skill,
    )

    estado = {"politica_ia": carregar_politica_tenant(tenant.id)}
    ok, motivo = verificar_skill(estado, skill_markdown, dependencias or [], is_system=False)
    return None if ok else motivo


@login_required
def skill_lista(request):
    """Lista de skills do catálogo do tenant."""
    skills = (
        scoped_skills(request)
        .select_related("department", "criado_por")
        .order_by("categoria", "nome")
    )
    return render(request, "skills/skill_lista.html", {"skills": skills})


@login_required
def skill_detalhe(request, skill_id):
    """Detalhe de uma skill + versões + agentes vinculados."""
    skill = get_object_or_404(scoped_skills(request), pk=skill_id)
    versoes = skill.versions.order_by("-version_number")[:20]
    agentes = AgentSkill.objects.filter(skill=skill).select_related("agent_template")
    return render(
        request,
        "skills/skill_detalhe.html",
        {
            "skill": skill,
            "versoes": versoes,
            "agentes_vinculados": agentes,
        },
    )


@requerir_supervisor
@require_http_methods(["GET", "POST"])
def skill_nova(request):
    """Wizard de 3 passos para criar skill: descricao -> preview -> aprovacao."""
    tenant = tenant_do(request)

    if request.method == "POST":
        step = request.POST.get("step", "1")

        if step == "1":
            descricao = request.POST.get("descricao", "").strip()
            nome = request.POST.get("nome", "").strip()
            if not descricao:
                messages.error(request, "Descreva o que a skill deve fazer.")
                return render(request, "skills/skill_wizard.html", {"step": 1})
            # Guardrail da Política de IA (fail-closed): avisa já no primeiro
            # passo para o usuário não preencher o wizard inteiro à toa.
            motivo = _bloqueio_politica_skill(tenant, descricao)
            if motivo:
                messages.error(request, f"Criação bloqueada pela Política de IA: {motivo}")
                return render(request, "skills/skill_wizard.html", {"step": 1})
            from skills.creator import gerar_skill_markdown

            skill_md = gerar_skill_markdown(nome=nome or "Skill Custom", descricao=descricao)
            request.session["skill_preview"] = {
                "nome": nome or "Skill Custom",
                "descricao": descricao,
                "markdown": skill_md,
            }
            return render(
                request, "skills/skill_wizard.html", {"step": 2, "preview": skill_md, "nome": nome}
            )

        elif step == "2":
            skill_md = request.POST.get("skill_markdown", "").strip()
            nome = request.POST.get("nome", "Skill Custom")
            resultado = analisar_skill(skill_md)
            request.session["skill_preview"]["markdown"] = skill_md
            request.session["skill_preview"]["resultado"] = resultado.to_dict()
            return render(
                request,
                "skills/skill_wizard.html",
                {
                    "step": 3,
                    "preview": skill_md,
                    "nome": nome,
                    "resultado": resultado,
                },
            )

        elif step == "3":
            preview = request.session.pop("skill_preview", {})
            skill_md = request.POST.get("skill_markdown", preview.get("markdown", ""))
            nome = preview.get("nome", "Skill Custom")
            # Guardrail da Política de IA (fail-closed): ponto autoritativo de
            # criação — a verificação usa o markdown final que vai ao banco.
            motivo = _bloqueio_politica_skill(tenant, skill_md)
            if motivo:
                messages.error(request, f"Criação bloqueada pela Política de IA: {motivo}")
                return render(request, "skills/skill_wizard.html", {"step": 1})
            skill = Skill.objects.create(
                tenant=tenant,
                nome=nome,
                descricao=preview.get("descricao", ""),
                categoria="custom",
                skill_markdown=skill_md,
                criado_por=employee_atual(request),
            )
            _log_audit(
                skill.id,
                "skill_criada",
                employee=employee_atual(request),
                after={"nome": skill.nome, "categoria": skill.categoria},
            )
            resultado = analisar_skill(skill_md)
            _log_audit(
                skill.id,
                "skill_analisada",
                employee=employee_atual(request),
                after=resultado.to_dict(),
            )
            _sync_politica_skill(request, tenant, skill)
            if not resultado.approved:
                messages.warning(
                    request,
                    f"Skill '{skill.nome}' criada, mas bloquada pela analise (score: {resultado.score}/100).",
                )
            else:
                messages.success(request, f"Skill '{skill.nome}' criada com sucesso.")
            return redirect("skills:skill_detalhe", skill_id=skill.id)

    return render(request, "skills/skill_wizard.html", {"step": 1})


@requerir_supervisor
@require_http_methods(["GET", "POST"])
def skill_editar(request, skill_id):
    """Editar skill existente."""
    skill = get_object_or_404(scoped_skills(request), pk=skill_id)
    if skill.is_system:
        messages.error(request, "Skills de sistema não podem ser editadas.")
        return redirect("skills:skill_detalhe", skill_id=skill.id)
    before = {"nome": skill.nome, "categoria": skill.categoria}
    if request.method == "POST":
        form = SkillForm(request.POST, instance=skill, tenant=tenant_do(request))
        if form.is_valid():
            # Guardrail da Política de IA: o form edita skill_markdown, então a
            # edição é tratada como recriação (fail-closed).
            motivo = _bloqueio_politica_skill(
                tenant_do(request),
                form.cleaned_data.get("skill_markdown") or "",
                skill.dependencias or [],
            )
            if motivo:
                messages.error(request, f"Alteração bloqueada pela Política de IA: {motivo}")
            else:
                skill = form.save()
                _log_audit(
                    skill.id,
                    "skill_atualizada",
                    employee=employee_atual(request),
                    before=before,
                    after={"nome": skill.nome, "categoria": skill.categoria},
                )
                messages.success(request, f"Skill '{skill.nome}' atualizada.")
                return redirect("skills:skill_detalhe", skill_id=skill.id)
    else:
        form = SkillForm(instance=skill, tenant=tenant_do(request))
    return render(
        request,
        "skills/skill_form.html",
        {
            "form": form,
            "titulo": f"Editar: {skill.nome}",
        },
    )


@requerir_supervisor
@require_http_methods(["POST"])
def skill_excluir(request, skill_id):
    """Excluir skill (PROTECT impede se vinculada a agente)."""
    skill = get_object_or_404(scoped_skills(request), pk=skill_id)
    if skill.is_system:
        messages.error(request, "Skills de sistema não podem ser excluídas.")
        return redirect("skills:skill_detalhe", skill_id=skill.id)
    if AgentSkill.objects.filter(skill=skill).exists():
        messages.error(
            request,
            f"Não é possível excluir '{skill.nome}': vinculada a agentes. Desvincule primeiro.",
        )
        return redirect("skills:skill_detalhe", skill_id=skill.id)
    _log_audit(
        skill.id, "skill_deletada", employee=employee_atual(request), before={"nome": skill.nome}
    )
    skill.delete()
    messages.success(request, f"Skill '{skill.nome}' excluída.")
    return redirect("skills:skill_lista")


@requerir_supervisor
@require_http_methods(["POST"])
def skill_toggle_ativa(request, link_id):
    """Ligar/desligar uma skill vinculada a um agente."""
    link = get_object_or_404(
        AgentSkill.objects.filter(
            pk=link_id,
            skill__in=scoped_skills(request),
            agent_template__in=scoped_templates(request),
        ),
        pk=link_id,
    )
    if link.skill.is_system:
        messages.error(request, "Skills de sistema não podem ser desativadas.")
        return redirect("interface_no_code:designer")
    link.ativa = not link.ativa
    link.save(update_fields=["ativa"])
    _log_audit(
        link.skill_id,
        "skill_ativa_toggle",
        employee=employee_atual(request),
        agent_template_id=link.agent_template_id,
        before={"ativa": not link.ativa},
        after={"ativa": link.ativa},
    )
    status = "ativada" if link.ativa else "desativada"
    messages.success(request, f"Skill '{link.skill.nome}' {status} para este agente.")
    return redirect("interface_no_code:designer")


@requerir_supervisor
@require_http_methods(["POST"])
def skill_toggle_primaria(request, link_id):
    """Definir skill como primária do agente."""
    link = get_object_or_404(
        AgentSkill.objects.filter(
            pk=link_id,
            skill__in=scoped_skills(request),
            agent_template__in=scoped_templates(request),
        ),
        pk=link_id,
    )
    if link.skill.is_system:
        messages.error(request, "Skills de sistema não podem ter primária alterada.")
        return redirect("interface_no_code:designer")
    AgentSkill.objects.filter(agent_template=link.agent_template, is_primary=True).update(
        is_primary=False
    )
    link.is_primary = True
    link.save(update_fields=["is_primary"])
    _log_audit(
        link.skill_id,
        "skill_primaria_toggle",
        employee=employee_atual(request),
        agent_template_id=link.agent_template_id,
        after={"is_primary": True},
    )
    messages.success(request, f"Skill '{link.skill.nome}' definida como primária.")
    return redirect("interface_no_code:designer")


@requerir_supervisor
@require_http_methods(["POST"])
def skill_compilar(request, template_id):
    """Compila skills vinculadas a um agente em AgentSpec."""
    from agente_runtime.especificacao.skill_parser import SkillInvalida
    from skills.business import compilar_skills, persistir_compilacao

    template = get_object_or_404(scoped_templates(request), pk=template_id)
    spec = compilar_skills(template)
    if spec is None:
        messages.warning(request, "Nenhuma skill ativa vinculada. Adicione skills primeiro.")
        return redirect("interface_no_code:designer")
    try:
        persistir_compilacao(template, spec, employee=employee_atual(request))
    except SkillInvalida as exc:
        messages.error(request, f"Erro na compilação: {exc}")
        return redirect("interface_no_code:designer")
    messages.success(request, f"Skills compiladas: {spec.blueprint} com {len(spec.tools)} tools.")
    return redirect("interface_no_code:designer")


@requerir_supervisor
@require_http_methods(["GET"])
def skill_exportar(request, skill_id):
    """Exporta skill como arquivo .md."""
    skill = get_object_or_404(scoped_skills(request), pk=skill_id)
    _log_audit(skill.id, "skill_exportada", employee=employee_atual(request))
    response = HttpResponse(skill.skill_markdown, content_type="text/markdown; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{skill.nome}.md"'
    return response


@requerir_supervisor
@require_http_methods(["GET", "POST"])
def skill_importar(request):
    """Importa skill a partir de arquivo .md."""
    if request.method == "POST":
        arquivo = request.FILES.get("arquivo")
        if not arquivo:
            messages.error(request, "Selecione um arquivo .md para importar.")
            return redirect("skills:skill_importar")
        try:
            conteudo = arquivo.read().decode("utf-8")
        except UnicodeDecodeError:
            messages.error(request, "Arquivo deve ser UTF-8.")
            return redirect("skills:skill_importar")

        from agente_runtime.especificacao.skill_parser import SkillInvalida
        from skills.business import _parsear_de_string

        try:
            spec = _parsear_de_string(conteudo)
        except SkillInvalida as exc:
            messages.error(request, f"SKILL.md inválido: {exc}")
            return redirect("skills:skill_importar")

        tenant = tenant_do(request)

        # Guardrail da Política de IA (fail-closed): markdown importado passa
        # pela mesma verificação da criação.
        motivo = _bloqueio_politica_skill(tenant, conteudo)
        if motivo:
            messages.error(request, f"Importação bloqueada pela Política de IA: {motivo}")
            return redirect("skills:skill_importar")

        skill, created = Skill.objects.update_or_create(
            tenant=tenant,
            nome=spec.nome,
            defaults={
                "descricao": spec.descricao,
                "categoria": "custom",
                "skill_markdown": conteudo,
                "criado_por": employee_atual(request),
            },
        )
        action = "skill_criada" if created else "skill_atualizada"
        _log_audit(
            skill.id,
            action,
            employee=employee_atual(request),
            after={"nome": skill.nome, "importado_de": arquivo.name},
        )

        resultado = analisar_skill(conteudo)
        _log_audit(
            skill.id,
            "skill_analisada",
            employee=employee_atual(request),
            after=resultado.to_dict(),
        )
        _sync_politica_skill(request, tenant, skill)

        if not resultado.approved:
            messages.warning(
                request,
                f"Skill '{skill.nome}' {'importada' if created else 'atualizada'}, "
                f"mas a análise de segurança BLOCOU (score: {resultado.score}/100). "
                f"Problemas encontrados: {len(resultado.issues)}. "
                f"Revise antes de usar.",
            )
        elif resultado.score < 80:
            messages.info(
                request,
                f"Skill '{skill.nome}' {'importada' if created else 'atualizada'}. "
                f"Análise: score {resultado.score}/100. Recomenda-se revisar alertas.",
            )
        else:
            msg = f"Skill '{skill.nome}' {'importada' if created else 'atualizada'} com sucesso."
            messages.success(request, msg)

        return redirect("skills:skill_detalhe", skill_id=skill.id)

    return render(request, "skills/skill_importar.html")


@requerir_supervisor
@require_http_methods(["GET", "POST"])
def skill_importar_zip(request):
    """Importa skill a partir de arquivo .zip com múltiplos artefatos.

    O .zip deve conter obrigatoriamente um SKILL.md e pode conter
    arquivos complementares (código, config, templates, dados, etc).
    """
    if request.method == "POST":
        arquivo = request.FILES.get("arquivo_zip")
        if not arquivo:
            messages.error(request, "Selecione um arquivo .zip para importar.")
            return redirect("skills:skill_importar_zip")

        if not arquivo.name.lower().endswith(".zip"):
            messages.error(request, "O arquivo deve ter extensão .zip.")
            return redirect("skills:skill_importar_zip")

        from io import BytesIO

        from agente_runtime.especificacao.skill_parser import (
            SkillInvalida,
            calcular_checksum_sha256,
            classificar_tipo_arquivo,
            parsear_skill_zip,
        )

        try:
            dados_zip = arquivo.read()
            checksum = calcular_checksum_sha256(BytesIO(dados_zip))
            spec, artefatos = parsear_skill_zip(BytesIO(dados_zip))
        except SkillInvalida as exc:
            messages.error(request, f"SKILL.md inválido: {exc}")
            return redirect("skills:skill_importar_zip")
        except zipfile.BadZipFile:
            messages.error(request, "Arquivo .zip corrompido ou inválido.")
            return redirect("skills:skill_importar_zip")
        except Exception as exc:  # noqa: BLE001
            messages.error(request, f"Erro ao processar .zip: {exc}")
            return redirect("skills:skill_importar_zip")

        tenant = tenant_do(request)

        # Guardrail da Política de IA (fail-closed): verifica o SKILL.md e as
        # dependências do requirements.txt junto do pacote, antes de criar.
        deps_zip: list[str] = []
        for caminho_dep, conteudo_dep in artefatos.items():
            if caminho_dep.endswith("requirements.txt"):
                try:
                    texto_dep = conteudo_dep.decode("utf-8")
                except UnicodeDecodeError:
                    texto_dep = ""
                deps_zip = [
                    linha.strip()
                    for linha in texto_dep.splitlines()
                    if linha.strip() and not linha.startswith("#")
                ]
                break
        motivo = _bloqueio_politica_skill(tenant, spec.skill_markdown, deps_zip)
        if motivo:
            messages.error(request, f"Importação bloqueada pela Política de IA: {motivo}")
            return redirect("skills:skill_importar_zip")

        # Cria ou atualiza a Skill
        skill, created = Skill.objects.update_or_create(
            tenant=tenant,
            nome=spec.nome,
            defaults={
                "descricao": spec.descricao,
                "categoria": "custom",
                "skill_markdown": spec.skill_markdown,
                "versao": spec.versao,
                "autor": spec.modelo.model_name if spec.modelo else "",
                "dependencias": [],  # preenchido abaixo se houver requirements.txt
                "checksum_sha256": checksum,
                "criado_por": employee_atual(request),
            },
        )
        action = "skill_criada" if created else "skill_atualizada"
        _log_audit(
            skill.id,
            action,
            employee=employee_atual(request),
            after={"nome": skill.nome, "importado_de": arquivo.name, "checksum": checksum},
        )

        # Salva artefatos como SkillBundle
        for caminho, conteudo_bytes in artefatos.items():
            tipo = classificar_tipo_arquivo(caminho)
            texto = ""
            try:
                texto = conteudo_bytes.decode("utf-8")
            except UnicodeDecodeError:
                texto = ""  # binário, fica apenas no campo arquivo

            # Salva arquivo no storage se for binário ou se quiser preservar o arquivo original
            arquivo_django = None
            if conteudo_bytes:
                from django.core.files.base import ContentFile

                nome_arquivo = Path(caminho).name
                arquivo_django = ContentFile(conteudo_bytes, name=nome_arquivo)

            SkillBundle.objects.update_or_create(
                skill=skill,
                caminho=caminho,
                defaults={
                    "conteudo": texto,
                    "arquivo": arquivo_django,
                    "file_type": tipo,
                    "tamanho_bytes": len(conteudo_bytes),
                },
            )

        # Atualiza dependências se houver requirements.txt
        req_conteudo = None
        for bundle in skill.bundles.all():
            if bundle.caminho.endswith("requirements.txt"):
                req_conteudo = bundle.ler_conteudo()
                break
        if req_conteudo:
            deps = [
                linha.strip()
                for linha in req_conteudo.splitlines()
                if linha.strip() and not linha.startswith("#")
            ]
            skill.dependencias = deps
            skill.save(update_fields=["dependencias"])

        # Analisa segurança da skill
        resultado = analisar_skill(spec.skill_markdown)
        _log_audit(
            skill.id,
            "skill_analisada",
            employee=employee_atual(request),
            after=resultado.to_dict(),
        )

        _sync_politica_skill(request, tenant, skill)

        if not resultado.approved:
            messages.warning(
                request,
                f"Skill '{skill.nome}' importada do .zip, mas a análise de segurança BLOCOU "
                f"(score: {resultado.score}/100). Problemas: {len(resultado.issues)}. "
                f"Revise antes de usar.",
            )
        elif resultado.score < 80:
            messages.info(
                request,
                f"Skill '{skill.nome}' importada do .zip. "
                f"Análise: score {resultado.score}/100. Recomenda-se revisar alertas.",
            )
        else:
            msg = f"Skill '{skill.nome}' importada do .zip com sucesso ({len(artefatos)} artefato(s))."
            messages.success(request, msg)

        return redirect("skills:skill_detalhe", skill_id=skill.id)

    return render(request, "skills/skill_importar_zip.html")


@requerir_supervisor
@require_http_methods(["POST"])
def skill_rollback(request, skill_id, version_number):
    """Rollback de uma skill para versão anterior."""
    skill = get_object_or_404(scoped_skills(request), pk=skill_id)
    if skill.is_system:
        messages.error(request, "Skills de sistema não podem ter rollback.")
        return redirect("skills:skill_detalhe", skill_id=skill.id)
    version = get_object_or_404(SkillVersion, skill=skill, version_number=version_number)
    before = {"skill_markdown": skill.skill_markdown[:200]}
    skill.skill_markdown = version.skill_markdown
    skill.save(update_fields=["skill_markdown", "updated_at"])
    _log_audit(
        skill.id,
        "skill_rollback",
        employee=employee_atual(request),
        before=before,
        after={"rollback_to": version_number},
    )
    messages.success(request, f"Skill '{skill.nome}' restaurada para v{version_number}.")
    return redirect("skills:skill_detalhe", skill_id=skill.id)


# ── Forms ──────────────────────────────────────────────────────────────


class SkillForm(forms.ModelForm):
    """Form para criar/editar skill no catálogo."""

    class Meta:
        model = Skill
        fields = ["nome", "descricao", "categoria", "department", "skill_markdown", "tags"]
        widgets = {
            "descricao": forms.Textarea(attrs={"rows": 3}),
            "skill_markdown": forms.Textarea(attrs={"rows": 15, "class": "monospace"}),
            "tags": forms.HiddenInput(),
        }

    def __init__(self, *args, tenant=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.tenant = tenant
        self.fields["department"].required = False
        self.fields["department"].empty_label = "Empresa (visível para todos)"
        self.fields["tags"].widget = forms.TextInput(attrs={"placeholder": "tag1, tag2, tag3"})
        if tenant:
            from multi_tenant.models import Department

            self.fields["department"].queryset = Department.objects.filter(tenant=tenant)

    def clean_nome(self):
        nome = self.cleaned_data["nome"].strip()
        qs = Skill.objects.filter(tenant=self.tenant, nome__iexact=nome)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError("Já existe uma skill com este nome neste tenant.")
        return nome

    def clean_tags(self):
        valor = self.cleaned_data.get("tags", "")
        if isinstance(valor, str):
            return [t.strip() for t in valor.split(",") if t.strip()]
        return valor or []

    def save(self, commit=True):
        instancia = super().save(commit=False)
        instancia.tenant = self.tenant
        if not instancia.criado_por_id:
            instancia.criado_por = (
                employee_atual(self._request) if hasattr(self, "_request") else None
            )
        if commit:
            instancia.save()
        return instancia
