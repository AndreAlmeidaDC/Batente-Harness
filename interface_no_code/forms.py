# TRACE: 008-alta-coesao-baixo-acoplamento | Forms da interface no-code (Django Forms). | sha256:9319af70
"""Forms da interface no-code (Django Forms).

Centraliza a entrada de dados das telas: onboarding, governança,
billing/motor LLM, designer, MCP e base de conhecimento.
"""

from django import forms
from django.contrib.auth.models import User
from django.db.models import Q

from agente_runtime.models import AgentTemplate
from billing_byok.models import BillingPlan, TenantByokConfig, TenantModelConfig
from billing_byok.services.planos import plano_gratuito
from mcp_hub.models import McpServerConnector
from multi_tenant.models import Department, Employee, GovernanceLevel, Tenant, UsuarioPermissao
from skills.models import Skill


class OnboardingForm(forms.Form):
    """Criação da empresa (tenant) com o Super Admin máster (RF-01 multi-tenant-auth)."""

    nome_empresa = forms.CharField(label="Nome da empresa", max_length=200)
    nome_departamento = forms.CharField(
        label="Primeiro departamento", max_length=200, initial="Geral"
    )
    plano = forms.ModelChoiceField(
        label="Plano de assinatura", queryset=BillingPlan.objects.all(), required=False
    )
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
        if (
            dados.get("senha")
            and dados.get("confirmar_senha")
            and dados["senha"] != dados["confirmar_senha"]
        ):
            self.add_error("confirmar_senha", "As senhas não conferem.")
        return dados

    def executar(self):
        """Cria tenant, departamento inicial, usuário e super admin. Retorna o User."""
        dados = self.cleaned_data
        # Item 23: cadastro público nasce "aguardando pagamento"; o super admin
        # do portal ativa (ACTIVE) depois da confirmação — gatekeeper bloqueia
        # sessões de tenants não ativos.
        tenant = Tenant.objects.create(
            name=dados["nome_empresa"], active_plan_status=Tenant.PENDING
        )
        departamento, _ = Department.objects.get_or_create(
            tenant=tenant,
            name=dados["nome_departamento"],
        )
        user = User.objects.create_user(
            username=dados["username"],
            email=dados["email"],
            password=dados["senha"],
            first_name=dados["nome_completo"],
        )

        Employee.objects.create(
            user=user, department=departamento, is_tenant_admin=True, is_department_admin=True
        )
        TenantByokConfig.objects.get_or_create(
            tenant=tenant, defaults={"plan": dados["plano"] or plano_gratuito()}
        )
        return user


class DepartamentoForm(forms.ModelForm):
    class Meta:
        model = Department
        fields = ["name", "description", "kind", "matriz", "supervisor_agent"]
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, tenant=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.tenant = tenant
        self.fields["kind"].label = "Tipo de unidade"
        # O modelo tem default (departamento): exigir a escolha no formulário
        # quebrava o cadastro sem o campo e não acrescentava informação.
        self.fields["kind"].required = False
        self.fields["kind"].initial = Department.KIND_DEPARTAMENTO
        self.fields["matriz"].label = "Matriz (obrigatório se for filial)"
        self.fields["matriz"].required = False
        self.fields["supervisor_agent"].label = "Agente supervisor"
        self.fields["supervisor_agent"].required = False
        self.fields[
            "supervisor_agent"
        ].help_text = "Agente que coordena os agentes do departamento (métricas e aprovações)."
        if tenant is not None:
            self.fields["supervisor_agent"].queryset = AgentTemplate.objects.filter(
                department__tenant=tenant
            )
            self.fields["matriz"].queryset = Department.objects.filter(
                tenant=tenant, kind=Department.KIND_MATRIZ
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

    def clean(self):
        dados = super().clean()
        if not dados.get("kind"):
            dados["kind"] = Department.KIND_DEPARTAMENTO
        kind = dados.get("kind")
        matriz = dados.get("matriz")
        if kind == Department.KIND_FILIAL and matriz is None:
            raise forms.ValidationError(
                {"matriz": "Filial deve apontar para uma matriz do mesmo tenant."}
            )
        if kind in (Department.KIND_MATRIZ, Department.KIND_DEPARTAMENTO) and matriz:
            raise forms.ValidationError({"matriz": "Apenas filiais podem ter matriz vinculada."})
        if matriz is not None and self.tenant is not None and matriz.tenant_id != self.tenant.id:
            raise forms.ValidationError({"matriz": "Matriz de outro tenant."})
        return dados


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
    """Criação de usuário + Employee com papel, departamento e privilégios granulares.

    O admin do tenant seleciona, com o menor privilégio possível, o que cada
    usuário humano pode usar e criar: modelos LLM, tools, MCPs, skills,
    orçamento disponível, entre outros recursos do Batente da empresa.
    """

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
    departamento = forms.ModelChoiceField(label="Departamento", queryset=Department.objects.none())
    governance_level = forms.ModelChoiceField(
        label="Nível de governança",
        queryset=GovernanceLevel.objects.none(),
        required=False,
        empty_label="— Sem nível —",
    )
    # ── Privilégios granulares (menor privilégio) ──────────────────────────
    modelos_llm = forms.ModelMultipleChoiceField(
        label="Modelos LLM disponíveis",
        queryset=TenantModelConfig.objects.none(),
        required=False,
        help_text="Modelos homologados pelo admin que este usuário pode selecionar nos agentes.",
    )
    tools_permitidas = forms.ModelMultipleChoiceField(
        label="Tools permitidas",
        queryset=None,  # preenchido no __init__ com slugs disponíveis
        required=False,
        help_text="Tools nativas que este usuário pode usar nos agentes.",
        widget=forms.CheckboxSelectMultiple,
    )
    mcps_permitidos = forms.ModelMultipleChoiceField(
        label="MCPs disponíveis",
        queryset=McpServerConnector.objects.none(),
        required=False,
        help_text="Conectores MCP que este usuário pode ativar nos agentes.",
    )
    skills_permitidas = forms.ModelMultipleChoiceField(
        label="Skills disponíveis",
        queryset=Skill.objects.none(),
        required=False,
        help_text="Skills que este usuário pode vincular a agentes.",
    )
    orcamento_disponivel = forms.DecimalField(
        label="Orçamento disponível (USD/mês)",
        required=False,
        decimal_places=2,
        min_value=0,
        help_text="Limite de gasto mensal deste usuário. Deixe em branco para sem limite.",
    )
    pode_criar_agentes = forms.BooleanField(
        label="Pode criar agentes",
        required=False,
        initial=False,
        help_text="Permite criar e configurar novos agentes no designer.",
    )
    pode_ver_custos = forms.BooleanField(
        label="Pode ver custos",
        required=False,
        initial=False,
        help_text="Permite consultar painel de custos e trace de execução.",
    )

    def __init__(self, *args, tenant=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.tenant = tenant
        self.fields["departamento"].queryset = Department.objects.filter(tenant=tenant)
        self.fields["governance_level"].queryset = GovernanceLevel.objects.filter(tenant=tenant)
        # Recursos do tenant (menor privilégio: nada selecionado por padrão).
        self.fields["modelos_llm"].queryset = TenantModelConfig.objects.filter(
            tenant=tenant
        ).filter(Q(api_key_vault_ref__gt="") | Q(api_key_cifrada__gt=""))
        self.fields["mcps_permitidos"].queryset = McpServerConnector.objects.filter(
            tenant=tenant, is_active=True
        )
        self.fields["skills_permitidas"].queryset = Skill.objects.filter(tenant=tenant)

        # Tools nativas disponíveis (slugs do ToolBus).
        from ferramentas.toolbus import nomes_disponiveis

        self.fields["tools_permitidas"].queryset = None  # não é ModelChoiceField
        self.fields["tools_permitidas"] = forms.MultipleChoiceField(
            label="Tools permitidas",
            choices=[(slug, slug) for slug in sorted(nomes_disponiveis())],
            required=False,
            help_text="Tools nativas que este usuário pode usar nos agentes.",
            widget=forms.CheckboxSelectMultiple,
        )

    def clean_username(self):
        username = self.cleaned_data["username"]
        if User.objects.filter(username=username).exists():
            raise forms.ValidationError("Este usuário já existe.")
        return username

    def executar(self):
        """Cria o User, Employee e UsuarioPermissao com os privilégios escolhidos."""
        dados = self.cleaned_data
        user = User.objects.create_user(
            username=dados["username"],
            email=dados["email"],
            password=dados["senha"],
            first_name=dados["nome_completo"],
        )

        papel = dados["papel"]
        employee = Employee.objects.create(
            user=user,
            department=dados["departamento"],
            governance_level=dados.get("governance_level"),
            is_department_admin=papel in ("supervisor", "admin"),
            is_tenant_admin=papel == "admin",
        )

        # Cria a permissão granular (menor privilégio).
        UsuarioPermissao.objects.create(
            employee=employee,
            modelos_llm_permitidos=[str(m.id) for m in dados.get("modelos_llm", [])],
            tools_permitidas=dados.get("tools_permitidas", []),
            mcps_permitidos=[str(m.id) for m in dados.get("mcps_permitidos", [])],
            skills_permitidas=[str(s.id) for s in dados.get("skills_permitidas", [])],
            orcamento_disponivel=dados.get("orcamento_disponivel"),
            pode_criar_agentes=dados.get("pode_criar_agentes", False),
            pode_ver_custos=dados.get("pode_ver_custos", False),
        )
        return user


class ModeloLLMForm(forms.ModelForm):
    """Configuração de um modelo LLM do motor (TenantModelConfig).

    A chave da API é obrigatória: é a chave do Batente da empresa e é
    necessária para que o modelo seja considerado completo e disponível
    aos usuários.
    """

    api_key = forms.CharField(
        label="Chave da API",
        required=True,
        widget=forms.PasswordInput(render_value=False),
        help_text="Chave da API do provedor. Cifrada e salva no Vault do tenant. "
        "Sem chave o modelo não fica disponível aos usuários.",
    )

    class Meta:
        model = TenantModelConfig
        fields = ["provider", "model_name", "api_base_url", "is_active"]
        widgets = {
            "api_base_url": forms.TextInput(attrs={"placeholder": "https://api.openai.com/v1"})
        }

    def __init__(self, *args, tenant=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.tenant = tenant
        # Na edição, não exige a chave novamente se já houver uma salva
        # (no Vault ou cifrada no banco).
        tem_chave_salva = bool(
            self.instance
            and self.instance.pk
            and (self.instance.api_key_vault_ref or self.instance.api_key_cifrada)
        )
        if tem_chave_salva:
            self.fields["api_key"].required = False
            self.fields["api_key"].widget.attrs["placeholder"] = (
                "Deixe em branco para manter a chave atual"
            )
            self.fields[
                "api_key"
            ].help_text = (
                "Deixe em branco para manter a chave já cadastrada. Preencha apenas para alterar."
            )

    def save(self, commit=True):
        instancia = super().save(commit=False)
        instancia.tenant = self.tenant
        if self.cleaned_data.get("api_key"):
            # Sempre cifra e grava no banco (isolamento por tenant, sem depender de Vault)
            from billing_byok.services.criptografia import cifrar

            instancia.api_key_cifrada = cifrar(self.cleaned_data["api_key"])

            # Se houver Vault, também grava como referência (compatibilidade)
            from billing_byok.services.vault import obter_adaptador_vault

            adaptador = obter_adaptador_vault()
            if adaptador is not None:
                instancia.api_key_vault_ref = adaptador.set_secret(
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
    """Painel BYOK editável (chave, provedor, modelo).

    O plano é sempre o único plano open-source (ilimitado) e o orçamento
    mensal não se aplica (sem limite). Apenas chave, provedor e modelo são
    configuráveis pelo administrador do tenant.
    """

    byok_api_key = forms.CharField(
        label="Chave BYOK (opcional)",
        required=False,
        widget=forms.PasswordInput(render_value=False),
        help_text="Se informada e houver Vault configurado, é gravada como referência no Vault. "
        "Se não houver Vault, defina a variável de ambiente correspondente no .env.",
    )

    platform_api_key = forms.CharField(
        label="Chave da plataforma (opcional)",
        required=False,
        widget=forms.PasswordInput(render_value=False),
        help_text="Se informada e houver Vault configurado, é gravada como referência no Vault. "
        "Se não houver Vault, defina a variável de ambiente correspondente no .env.",
    )

    class Meta:
        model = TenantByokConfig
        fields = [
            "plan",
            "byok_enabled",
            "byok_provider",
            "byok_model_name",
            "byok_api_base_url",
        ]
        widgets = {
            "plan": forms.Select(attrs={"disabled": "disabled"}),
            "byok_provider": forms.Select(
                choices=[("", "Selecione o provedor")] + list(TenantModelConfig.PROVIDER_CHOICES)
            ),
            "byok_api_base_url": forms.TextInput(attrs={"placeholder": "https://api.exemplo.com"}),
        }

    def save(self, commit=True):
        instancia = super().save(commit=False)
        if self.cleaned_data.get("byok_api_key") or self.cleaned_data.get("platform_api_key"):
            from billing_byok.services.vault import obter_adaptador_vault

            adaptador = obter_adaptador_vault()
            if adaptador is not None:
                if self.cleaned_data.get("byok_api_key"):
                    instancia.byok_api_key_vault_ref = adaptador.set_secret(
                        str(instancia.tenant_id),
                        instancia.byok_provider or "byok",
                        self.cleaned_data["byok_api_key"],
                    )
                if self.cleaned_data.get("platform_api_key"):
                    instancia.platform_api_key_vault_ref = adaptador.set_secret(
                        str(instancia.tenant_id),
                        "platform",
                        self.cleaned_data["platform_api_key"],
                    )
            # Sem Vault: as chaves devem ser definidas como variáveis de
            # ambiente no .env (ex: OPENAI_API_KEY=...). Não armazenamos
            # a chave em claro no banco.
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
    descricao = forms.CharField(label="Descrição (opcional)", max_length=255, required=False)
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
