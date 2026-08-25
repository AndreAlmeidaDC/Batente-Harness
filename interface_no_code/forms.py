"""Forms da interface no-code (Django Forms).

Centraliza a entrada de dados das telas: onboarding, governança,
billing/motor LLM, designer, MCP e base de conhecimento.
"""

import json

from django import forms
from django.contrib.auth.models import User

from agente_runtime.models import AgentTemplate
from billing_byok.models import BillingPlan, TenantByokConfig, TenantModelConfig
from multi_tenant.models import Department, Employee, GovernanceLevel, Tenant


class OnboardingForm(forms.Form):
    """Criação da empresa (tenant) com o Super Admin máster (RF-01 multi-tenant-auth)."""

    nome_empresa = forms.CharField(label="Nome da empresa", max_length=200)
    nome_departamento = forms.CharField(
        label="Primeiro departamento", max_length=200, initial="Geral"
    )
    plano = forms.ModelChoiceField(label="Plano de assinatura", queryset=BillingPlan.objects.all())
    username = forms.CharField(label="Usuário do administrador", max_length=150)
    nome_completo = forms.CharField(label="Nome completo", max_length=150)
    email = forms.EmailField(label="E-mail")
    senha = forms.CharField(label="Senha", widget=forms.PasswordInput)
    confirmar_senha = forms.CharField(label="Confirmar senha", widget=forms.PasswordInput)

    def clean_username(self):
        username = self.cleaned_data["username"]
        if User.objects.filter(username=username).exists():
            raise forms.ValidationError("Este usuário já existe.")
        return username

    def clean(self):
        dados = super().clean()
        if dados.get("senha") and dados.get("confirmar_senha") and dados["senha"] != dados["confirmar_senha"]:
            self.add_error("confirmar_senha", "As senhas não conferem.")
        return dados

    def executar(self):
        """Cria tenant, departamento inicial, usuário e super admin. Retorna o User."""
        dados = self.cleaned_data
        tenant = Tenant.objects.create(name=dados["nome_empresa"], active_plan_status="ACTIVE")
        departamento = Department.objects.create(
            tenant=tenant, name=dados["nome_departamento"]
        )
        user = User.objects.create_user(
            username=dados["username"],
            email=dados["email"],
            password=dados["senha"],
            first_name=dados["nome_completo"],
        )
        from multi_tenant.models import Employee

        Employee.objects.create(
            user=user, department=departamento, is_tenant_admin=True, is_department_admin=True
        )
        TenantByokConfig.objects.get_or_create(tenant=tenant, defaults={"plan": dados["plano"]})
        return user


class DepartamentoForm(forms.ModelForm):
    class Meta:
        model = Department
        fields = ["name", "description", "supervisor_agent"]
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, tenant=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.tenant = tenant
        self.fields["supervisor_agent"].label = "Agente supervisor"
        self.fields["supervisor_agent"].required = False
        self.fields["supervisor_agent"].help_text = "Agente que coordena os agentes do departamento (métricas e aprovações)."
        if tenant is not None:
            self.fields["supervisor_agent"].queryset = AgentTemplate.objects.filter(
                department__tenant=tenant
            )

    def save(self, commit=True):
        instancia = super().save(commit=False)
        instancia.tenant = self.tenant
        if commit:
            instancia.save()
        return instancia

    def clean_name(self):
        nome = self.cleaned_data["name"].strip()
        qs = Department.objects.filter(tenant=self.tenant, name__iexact=nome)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError("Já existe um departamento com este nome.")
        return nome


class NivelGovernancaForm(forms.ModelForm):
    class Meta:
        model = GovernanceLevel
        fields = [
            "name",
            "pode_criar_agentes",
            "pode_gerenciar_departamentos",
            "pode_gerenciar_usuarios",
            "pode_executar_rotinas",
            "pode_ver_auditoria",
            "pode_gerenciar_billing",
        ]
        widgets = {
            "pode_criar_agentes": forms.CheckboxInput(),
            "pode_gerenciar_departamentos": forms.CheckboxInput(),
            "pode_gerenciar_usuarios": forms.CheckboxInput(),
            "pode_executar_rotinas": forms.CheckboxInput(),
            "pode_ver_auditoria": forms.CheckboxInput(),
            "pode_gerenciar_billing": forms.CheckboxInput(),
        }

    def __init__(self, *args, tenant=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.tenant = tenant

    def save(self, commit=True):
        instancia = super().save(commit=False)
        instancia.tenant = self.tenant
        if commit:
            instancia.save()
        return instancia


class UsuarioForm(forms.Form):
    """Criação de usuário + Employee com papel e departamento."""

    PAPEIS = (
        ("funcionario", "Funcionário"),
        ("supervisor", "Supervisor do departamento"),
        ("admin", "Super Admin (tenant)"),
    )

    username = forms.CharField(label="Usuário", max_length=150)
    nome_completo = forms.CharField(label="Nome completo", max_length=150)
    email = forms.EmailField(label="E-mail")
    senha = forms.CharField(label="Senha", widget=forms.PasswordInput)
    papel = forms.ChoiceField(label="Papel", choices=PAPEIS)
    departamento = forms.ModelChoiceField(
        label="Departamento", queryset=Department.objects.none()
    )
    governance_level = forms.ModelChoiceField(
        label="Nível de governança", queryset=GovernanceLevel.objects.none(),
        required=False, empty_label="— Sem nível —",
    )

    def __init__(self, *args, tenant=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.tenant = tenant
        self.fields["departamento"].queryset = Department.objects.filter(tenant=tenant)
        self.fields["governance_level"].queryset = GovernanceLevel.objects.filter(tenant=tenant)

    def clean_username(self):
        username = self.cleaned_data["username"]
        if User.objects.filter(username=username).exists():
            raise forms.ValidationError("Este usuário já existe.")
        return username

    def executar(self):
        """Cria o User e o Employee com o papel escolhido."""
        dados = self.cleaned_data
        user = User.objects.create_user(
            username=dados["username"],
            email=dados["email"],
            password=dados["senha"],
            first_name=dados["nome_completo"],
        )
        from multi_tenant.models import Employee

        papel = dados["papel"]
        Employee.objects.create(
            user=user,
            department=dados["departamento"],
            governance_level=dados.get("governance_level"),
            is_department_admin=papel in ("supervisor", "admin"),
            is_tenant_admin=papel == "admin",
        )
        return user


class ModeloLLMForm(forms.ModelForm):
    """Configuração de um modelo LLM do motor (TenantModelConfig)."""

    api_key = forms.CharField(
        label="Chave da API (opcional, armazenada no Vault)",
        required=False,
        widget=forms.PasswordInput(render_value=False),
        help_text="Se informada, é gravada como referência no Vault.",
    )

    class Meta:
        model = TenantModelConfig
        fields = ["provider", "model_name", "api_base_url", "is_active"]
        widgets = {"api_base_url": forms.TextInput(attrs={"placeholder": "https://api.openai.com/v1"})}

    def __init__(self, *args, tenant=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.tenant = tenant

    def save(self, commit=True):
        instancia = super().save(commit=False)
        instancia.tenant = self.tenant
        if self.cleaned_data.get("api_key"):
            from billing_byok.services.vault import obter_adaptador_vault

            instancia.api_key_vault_ref = obter_adaptador_vault().set_secret(
                str(self.tenant_id()), instancia.provider, self.cleaned_data["api_key"]
            )
        if commit:
            instancia.save()
            if instancia.is_active:
                TenantModelConfig.objects.filter(tenant=self.tenant, is_active=True).exclude(
                    pk=instancia.pk
                ).update(is_active=False)
        return instancia

    def tenant_id(self):
        return self.tenant.id if self.tenant else None


class ByokForm(forms.ModelForm):
    """Painel BYOK editável (chave, provedor, orçamento)."""

    byok_api_key = forms.CharField(
        label="Chave BYOK (opcional, gravada no Vault)",
        required=False,
        widget=forms.PasswordInput(render_value=False),
    )

    class Meta:
        model = TenantByokConfig
        fields = [
            "plan",
            "byok_enabled",
            "byok_provider",
            "byok_model_name",
            "byok_api_base_url",
            "max_monthly_budget",
        ]
        widgets = {
            "byok_provider": forms.Select(
                choices=[("", "Selecione o provedor")] + list(TenantModelConfig.PROVIDER_CHOICES)
            ),
            "byok_api_base_url": forms.TextInput(attrs={"placeholder": "https://api.exemplo.com"}),
        }

    def save(self, commit=True):
        instancia = super().save(commit=False)
        if self.cleaned_data.get("byok_api_key"):
            from billing_byok.services.vault import obter_adaptador_vault

            instancia.byok_api_key_vault_ref = obter_adaptador_vault().set_secret(
                str(instancia.tenant_id), instancia.byok_provider or "byok",
                self.cleaned_data["byok_api_key"],
            )
        if commit:
            instancia.save()
        return instancia



class DocumentoForm(forms.Form):
    """Upload de arquivo para a base de conhecimento RAG (com camada)."""

    ESCOPOS = (
        ("empresa", "Empresa (toda a organização)"),
        ("departamento", "Departamento"),
        ("agente", "Agente específico"),
    )

    arquivo = forms.FileField(label="Arquivo (PDF, DOCX, XLSX, PPTX, TXT, MD)")
    descricao = forms.CharField(
        label="Descrição (opcional)", max_length=255, required=False
    )
    escopo = forms.ChoiceField(label="Camada de conhecimento", choices=ESCOPOS)
    agent_template = forms.ModelChoiceField(
        label="Agente",
        queryset=AgentTemplate.objects.none(),
        required=False,
        help_text="Obrigatório quando a camada é 'Agente'.",
    )

    def __init__(self, *args, tenant=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.tenant = tenant
        if tenant is not None:
            self.fields["agent_template"].queryset = AgentTemplate.objects.filter(
                department__tenant=tenant
            )

    def clean(self):
        dados = super().clean()
        if dados.get("escopo") == "agente" and not dados.get("agent_template"):
            self.add_error("agent_template", "Informe o agente da camada 'Agente'.")
        return dados


class AgenteForm(forms.ModelForm):
    """Edicao de um template de agente (prompt, ferramentas, modelo LLM, hiperparametros)."""

    CAMADAS_RAG = (
        ("agente", "Agente (so deste agente)"),
        ("departamento", "Departamento"),
        ("empresa", "Empresa"),
    )

    tool_allowlist_text = forms.CharField(
        label="Ferramentas permitidas (uma por linha)",
        required=False,
        widget=forms.Textarea(attrs={"rows": 4}),
    )
    rag_camadas = forms.MultipleChoiceField(
        label="Camadas de conhecimento (RAG)",
        required=False,
        choices=CAMADAS_RAG,
        widget=forms.CheckboxSelectMultiple,
    )

    class Meta:
        model = AgentTemplate
        fields = [
            "name", "role", "employee", "persona_prompt", "model_config", "blueprint",
            "plugins", "temperature", "top_p", "max_tokens", "frequency_penalty", "presence_penalty",
        ]
        widgets = {"persona_prompt": forms.Textarea(attrs={"rows": 6})}

    def __init__(self, *args, tenant=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.tenant = tenant
        self.fields["model_config"].queryset = TenantModelConfig.objects.filter(tenant=tenant)
        self.fields["employee"].label = "Funcionario dono"
        self.fields["employee"].required = False
        self.fields["employee"].queryset = Employee.objects.filter(department__tenant=tenant)
        self.fields["role"].required = False

        # Filtrar plugins ativos
        from plugin.models import Plugin
        self.fields["plugins"].label = "Plugins Claude Code"
        self.fields["plugins"].help_text = "Selecione os plugins que este agente deve utilizar (opcional)."
        self.fields["plugins"].queryset = Plugin.objects.filter(status="ACTIVE")

        if self.instance.pk and self.instance.tool_allowlist:
            self.fields["tool_allowlist_text"].initial = "\n".join(self.instance.tool_allowlist)
        if self.instance.pk and self.instance.rag_camadas:
            self.fields["rag_camadas"].initial = self.instance.rag_camadas

    def save(self, commit=True):
        instancia = super().save(commit=False)
        linhas = (self.cleaned_data.get("tool_allowlist_text") or "").strip()
        instancia.tool_allowlist = [l.strip() for l in linhas.splitlines() if l.strip()]
        instancia.rag_camadas = self.cleaned_data.get("rag_camadas") or []
        if commit:
            instancia.save()
            self.save_m2m()  # Salvar campos ManyToMany (plugins, mcp_servers)
        return instancia