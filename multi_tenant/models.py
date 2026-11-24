# TRACE: 008-alta-coesao-baixo-acoplamento | Tenant, Department, Employee, GovernanceLevel | sha256:5ca78b70
"""Modelos de multi-tenancy e governança do Harness Base PME.

Cada tenant (empresa) possui departamentos, funcionários e níveis de
governança. O isolamento multi-tenant **não** é automático: toda query
de negócio deve filtrar tenant (e, quando aplicável, department) de forma
explícita — via `.tenant()`/`.department()` do `TenantScopedManager` ou
via `filter(tenant=...)` no ponto de chamada.
"""

import uuid

from django.contrib.auth.models import User
from django.db import models


class TenantScopedManager(models.Manager):
    """Manager com helpers de escopo multi-tenant.

    **Não** filtra automaticamente: `get_queryset()` devolve o conjunto
    completo. Use os helpers abaixo em toda query de negócio.

    Leitura intencionalmente sem escopo (super_admin, seeds, migrações,
    relatórios de plataforma) deve passar por `.unscoped()` e justificar
    no comentário do ponto de chamada — nunca por "esquecer" o filtro.
    """

    def unscoped(self):
        """Query deliberadamente cross-tenant (super_admin/seeds/migrações).

        Justifique o uso no ponto de chamada; não use em regra de negócio.
        """
        return super().get_queryset()

    def tenant(self, tenant_id):
        """Filtra queryset pelo tenant informado."""
        return self.get_queryset().filter(tenant_id=tenant_id)

    def department(self, tenant_id, department_id):
        """Filtra queryset pelo departamento informado dentro do tenant."""
        return self.tenant(tenant_id).filter(department_id=department_id)


class Tenant(models.Model):
    """Empresa cliente que opera seus próprios agentes."""

    PLAN_STATUS = (
        ("PENDING", "Aguardando pagamento"),
        ("ACTIVE", "Ativo"),
        ("PAST_DUE", "Pagamento em atraso"),
        ("SUSPENDED", "Suspenso"),
        ("CANCELED", "Cancelado"),
    )

    ACTIVE = "ACTIVE"
    #: Cadastro público nasce aqui até o pagamento confirmar (item 23).
    PENDING = "PENDING"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField("Razão social", max_length=200)
    cnpj = models.CharField(
        "CNPJ",
        max_length=18,
        unique=True,
        help_text="Número do CNPJ da empresa (formato: 00.000.000/0000-00)",
        blank=True,
        null=True,
    )
    active_plan_status = models.CharField(
        "Status do plano", max_length=20, choices=PLAN_STATUS, default=ACTIVE
    )
    created_at = models.DateTimeField("Criado em", auto_now_add=True)
    llm_cache_enabled = models.BooleanField(
        "Cache LLM habilitado",
        default=True,
        help_text="Habilita cache de respostas LLM para economizar tokens",
    )

    objects = TenantScopedManager()

    class Meta:
        verbose_name = "Tenant"
        verbose_name_plural = "Tenants"

    def __str__(self):
        return self.name

    def is_active(self):
        """Indica se o tenant pode iniciar sessões."""
        return self.active_plan_status == self.ACTIVE


class Department(models.Model):
    """Departamento dentro de um tenant (matriz, filial ou setor)."""

    KIND_MATRIZ = "matriz"
    KIND_FILIAL = "filial"
    KIND_DEPARTAMENTO = "departamento"
    KIND_CHOICES = (
        (KIND_MATRIZ, "Matriz"),
        (KIND_FILIAL, "Filial"),
        (KIND_DEPARTAMENTO, "Departamento"),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(
        Tenant, on_delete=models.PROTECT, related_name="departments", verbose_name="Tenant"
    )
    name = models.CharField("Nome do departamento", max_length=200)
    description = models.TextField("Descrição", blank=True)
    kind = models.CharField(
        "Tipo de unidade",
        max_length=20,
        choices=KIND_CHOICES,
        default=KIND_DEPARTAMENTO,
        help_text="Matriz, filial ou departamento operacional da PME.",
    )
    matriz = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="filiais",
        verbose_name="Matriz",
        help_text="Para filiais: unidade matriz dona desta filial (mesmo tenant).",
    )
    supervisor_agent = models.ForeignKey(
        "agente_runtime.AgentTemplate",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="departments_supervised",
        verbose_name="Agente supervisor",
        help_text="Agente que coordena os agentes do departamento (métricas e aprovações)",
    )

    objects = TenantScopedManager()

    class Meta:
        verbose_name = "Departamento"
        verbose_name_plural = "Departamentos"
        constraints = [
            models.UniqueConstraint(fields=["tenant", "name"], name="unique_department_per_tenant"),
            models.CheckConstraint(
                condition=(
                    models.Q(kind="filial", matriz__isnull=False)
                    | models.Q(kind__in=["matriz", "departamento"], matriz__isnull=True)
                ),
                name="department_kind_matriz_consistente",
            ),
        ]

    def __str__(self):
        return f"{self.tenant.name} / {self.name}"

    @property
    def e_matriz(self) -> bool:
        """True se esta unidade é a matriz da PME."""
        return self.kind == self.KIND_MATRIZ

    @property
    def e_filial(self) -> bool:
        """True se esta unidade é filial vinculada a uma matriz."""
        return self.kind == self.KIND_FILIAL


class Employee(models.Model):
    """Funcionário vinculado a um departamento."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(
        User, on_delete=models.CASCADE, related_name="employee", verbose_name="Usuário"
    )
    department = models.ForeignKey(
        Department, on_delete=models.PROTECT, related_name="employees", verbose_name="Departamento"
    )
    governance_level = models.ForeignKey(
        "GovernanceLevel",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="employees",
        verbose_name="Nível de governança",
        help_text="Nível de permissões deste funcionário.",
    )
    is_department_admin = models.BooleanField(
        "Admin do departamento",
        default=False,
        help_text="Pode supervisionar agentes do departamento",
    )
    is_tenant_admin = models.BooleanField(
        "Super Admin do tenant",
        default=False,
        help_text="Dono da empresa: governa departamentos, usuários e billing",
    )

    objects = TenantScopedManager()

    class Meta:
        verbose_name = "Funcionário"
        verbose_name_plural = "Funcionários"

    def __str__(self):
        return self.user.get_full_name() or self.user.username

    def get_tenant(self):
        """Retorna o tenant do funcionário."""
        return self.department.tenant


class UsuarioPermissao(models.Model):
    """Privilégios granulares de um funcionário dentro do tenant.

    O admin do tenant seleciona, com o menor privilégio possível, o que cada
    usuário humano pode usar e criar: modelos LLM, tools, MCPs, skills,
    orçamento disponível, entre outros recursos do Batente da empresa.
    """

    employee = models.OneToOneField(
        Employee,
        on_delete=models.CASCADE,
        related_name="permissao",
        verbose_name="Funcionário",
    )
    modelos_llm_permitidos = models.JSONField(
        "Modelos LLM permitidos",
        default=list,
        blank=True,
        help_text="IDs dos TenantModelConfig que este usuário pode selecionar.",
    )
    tools_permitidas = models.JSONField(
        "Tools permitidas",
        default=list,
        blank=True,
        help_text="Slugs de tools nativas que este usuário pode usar nos agentes.",
    )
    mcps_permitidos = models.JSONField(
        "MCPs permitidos",
        default=list,
        blank=True,
        help_text="IDs dos McpServerConnector que este usuário pode ativar.",
    )
    skills_permitidas = models.JSONField(
        "Skills permitidas",
        default=list,
        blank=True,
        help_text="IDs de Skill que este usuário pode vincular a agentes.",
    )
    orcamento_disponivel = models.DecimalField(
        "Orçamento disponível (USD/mês)",
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Limite de gasto mensal deste usuário. Nulo = sem limite.",
    )
    pode_criar_agentes = models.BooleanField(
        "Pode criar agentes",
        default=False,
        help_text="Permite criar e configurar novos agentes no designer.",
    )
    pode_ver_custos = models.BooleanField(
        "Pode ver custos",
        default=False,
        help_text="Permite consultar painel de custos e trace de execução.",
    )
    criado_em = models.DateTimeField("Criado em", auto_now_add=True)
    atualizado_em = models.DateTimeField("Atualizado em", auto_now=True)

    objects = TenantScopedManager()

    class Meta:
        verbose_name = "Permissão de usuário"
        verbose_name_plural = "Permissões de usuários"

    def __str__(self):
        return f"Permissão de {self.employee}"

    def get_tenant(self):
        return self.employee.get_tenant()


class GovernanceLevel(models.Model):
    """Nível de governança customizado criado pelo super admin.

    As permissões são booleanas explícitas, cada uma descrevendo o que o
    nível permite fazer na atuação dos agentes da empresa.
    """

    PERMISSOES = (
        (
            "pode_criar_agentes",
            "Criar agentes",
            "Permite criar e configurar novos agentes no designer.",
        ),
        (
            "pode_gerenciar_departamentos",
            "Gerenciar departamentos",
            "Permite criar, editar e excluir departamentos e presets.",
        ),
        (
            "pode_gerenciar_usuarios",
            "Gerenciar usuários",
            "Permite criar funcionários e definir seus papéis e permissões.",
        ),
        (
            "pode_executar_rotinas",
            "Executar tarefas rotineiras",
            "Permite criar e executar tarefas rotineiras (temporizador e gatilhos).",
        ),
        (
            "pode_ver_auditoria",
            "Ver auditoria",
            "Permite consultar custos, trace e eventos de segurança dos agentes.",
        ),
        (
            "pode_gerenciar_billing",
            "Gerenciar billing",
            "Permite configurar modelos LLM, chaves BYOK, planos e faturas.",
        ),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(
        Tenant, on_delete=models.CASCADE, related_name="governance_levels", verbose_name="Tenant"
    )
    name = models.CharField("Nome do nível", max_length=100)
    pode_criar_agentes = models.BooleanField(
        "Criar agentes",
        default=False,
        help_text="Permite criar e configurar novos agentes no designer.",
    )
    pode_gerenciar_departamentos = models.BooleanField(
        "Gerenciar departamentos",
        default=False,
        help_text="Permite criar, editar e excluir departamentos e presets.",
    )
    pode_gerenciar_usuarios = models.BooleanField(
        "Gerenciar usuários",
        default=False,
        help_text="Permite criar funcionários e definir seus papéis e permissões.",
    )
    pode_executar_rotinas = models.BooleanField(
        "Executar tarefas rotineiras",
        default=False,
        help_text="Permite criar e executar tarefas rotineiras (temporizador e gatilhos).",
    )
    pode_ver_auditoria = models.BooleanField(
        "Ver auditoria",
        default=False,
        help_text="Permite consultar custos, trace e eventos de segurança dos agentes.",
    )
    pode_gerenciar_billing = models.BooleanField(
        "Gerenciar billing",
        default=False,
        help_text="Permite configurar modelos LLM, chaves BYOK, planos e faturas.",
    )
    permission_scope = models.JSONField(
        "Escopo de permissões (JSON legado)", default=dict, blank=True, editable=False
    )

    objects = TenantScopedManager()

    class Meta:
        verbose_name = "Nível de governança"
        verbose_name_plural = "Níveis de governança"

    def __str__(self):
        return f"{self.tenant.name} / {self.name}"

    def permissoes_ativas(self):
        """Lista de tuplas (label, descrição) das permissões habilitadas."""
        return [
            (campo, label, desc) for campo, label, desc in self.PERMISSOES if getattr(self, campo)
        ]

    def can_approve_risk(self, risk_level):
        """Valida se o nível de governança do aprovador cobre o risco da operação."""
        risk = (risk_level or "low").lower()
        required_permission = {
            "low": None,
            "medium": "pode_executar_rotinas",
            "high": "pode_executar_rotinas",
            "critical": "pode_gerenciar_usuarios",
        }.get(risk)

        if required_permission is None:
            return True
        return bool(getattr(self, required_permission, False))


class MachineInstance(models.Model):
    """Instância local autorizada para execução de ações do usuário.

    Cada máquina cliente recebe um identificador próprio, garantindo que a
    execução siga o contexto da instância correta e não do host global.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(
        Tenant,
        on_delete=models.PROTECT,
        related_name="machine_instances",
        verbose_name="Tenant",
    )
    user = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="machine_instances",
        verbose_name="Usuário",
    )
    instance_key = models.CharField("Chave da instância", max_length=200, unique=True)
    name = models.CharField("Nome da máquina", max_length=200, blank=True)
    is_active = models.BooleanField("Ativa", default=True)
    created_at = models.DateTimeField("Criado em", auto_now_add=True)

    objects = TenantScopedManager()

    class Meta:
        verbose_name = "Instância local"
        verbose_name_plural = "Instâncias locais"

    def __str__(self):
        return f"{self.name or self.instance_key} ({self.user_id})"


class ResourceScope(models.Model):
    """Escopo de um recurso autorizado, como rede compartilhada ou nuvem."""

    SCOPE_TYPES = (
        ("local", "Local"),
        ("network_share", "Compartilhamento de rede"),
        ("cloud", "Nuvem"),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(
        Tenant,
        on_delete=models.CASCADE,
        related_name="resource_scopes",
        verbose_name="Tenant",
    )
    name = models.CharField("Nome do escopo", max_length=200)
    scope_type = models.CharField(
        "Tipo de escopo",
        max_length=20,
        choices=SCOPE_TYPES,
        default="local",
    )
    resource_id = models.CharField("Identificador do recurso", max_length=255, unique=True)
    path = models.CharField("Caminho ou recurso mapeado", max_length=500, blank=True)
    allowed_departments = models.JSONField(
        "Departamentos autorizados",
        default=list,
        blank=True,
        help_text="Lista de departamentos que podem acessar este recurso.",
    )
    allowed_actions = models.JSONField(
        "Ações permitidas",
        default=list,
        blank=True,
        help_text="Ações permitidas para este recurso, como read, write, list.",
    )
    allow_read = models.BooleanField("Permite leitura", default=True)
    allow_write = models.BooleanField("Permite escrita", default=False)
    created_at = models.DateTimeField("Criado em", auto_now_add=True)

    objects = TenantScopedManager()

    class Meta:
        verbose_name = "Escopo de recurso"
        verbose_name_plural = "Escopos de recurso"

    def __str__(self):
        return f"{self.name} ({self.resource_id})"


class PolicyRule(models.Model):
    """Regra de política que decide permitir, negar ou aprovar uma ação."""

    DECISIONS = (
        ("allow", "Permitir"),
        ("deny", "Negar"),
        ("require_approval", "Exigir aprovação"),
    )

    RISK_LEVELS = (
        ("low", "Baixo"),
        ("medium", "Médio"),
        ("high", "Alto"),
        ("critical", "Crítico"),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(
        Tenant,
        on_delete=models.CASCADE,
        related_name="policy_rules",
        verbose_name="Tenant",
    )
    resource_scope = models.ForeignKey(
        ResourceScope,
        on_delete=models.CASCADE,
        related_name="policy_rules",
        verbose_name="Escopo do recurso",
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        related_name="policy_rules",
        verbose_name="Departamento",
    )
    machine = models.ForeignKey(
        MachineInstance,
        on_delete=models.PROTECT,
        related_name="policy_rules",
        verbose_name="Instância",
    )
    action = models.CharField("Ação", max_length=50)
    decision = models.CharField(
        "Decisão",
        max_length=20,
        choices=DECISIONS,
        default="allow",
    )
    risk_level = models.CharField(
        "Nível de risco",
        max_length=20,
        choices=RISK_LEVELS,
        default="low",
    )
    reason = models.TextField("Motivo", blank=True)
    created_at = models.DateTimeField("Criado em", auto_now_add=True)

    objects = TenantScopedManager()

    class Meta:
        verbose_name = "Regra de política"
        verbose_name_plural = "Regras de política"

    def __str__(self):
        return f"{self.department.name} / {self.action} -> {self.decision}"


class ExecutionRequest(models.Model):
    """Pedido de execução enviado para a instância local autorizada."""

    STATUS = (
        ("pending_policy", "Aguardando política"),
        ("approved", "Aprovada"),
        ("denied", "Negada"),
        ("completed", "Concluída"),
        ("failed", "Falhou"),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(
        Tenant,
        on_delete=models.CASCADE,
        related_name="execution_requests",
        verbose_name="Tenant",
    )
    user = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="execution_requests",
        verbose_name="Usuário",
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        related_name="execution_requests",
        verbose_name="Departamento",
    )
    machine = models.ForeignKey(
        MachineInstance,
        on_delete=models.PROTECT,
        related_name="execution_requests",
        verbose_name="Instância",
    )
    resource_scope = models.ForeignKey(
        ResourceScope,
        on_delete=models.PROTECT,
        related_name="execution_requests",
        verbose_name="Escopo do recurso",
    )
    session = models.ForeignKey(
        "agente_runtime.AgentSession",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="execution_requests",
        verbose_name="Sessão do agente",
        help_text="Sessão que originou o pedido (ciclo de aprovação do agente).",
    )
    action = models.CharField("Ação", max_length=50)
    payload = models.JSONField("Payload", default=dict, blank=True)
    status = models.CharField(
        "Status",
        max_length=20,
        choices=STATUS,
        default="pending_policy",
    )
    risk_level = models.CharField(
        "Nível de risco",
        max_length=20,
        default="low",
    )
    approval_required = models.BooleanField("Exige aprovação", default=False)
    created_at = models.DateTimeField("Criado em", auto_now_add=True)

    objects = TenantScopedManager()

    class Meta:
        verbose_name = "Pedido de execução"
        verbose_name_plural = "Pedidos de execução"
        indexes = [
            models.Index(fields=["tenant", "status"], name="execreq_tenant_status_idx"),
            models.Index(fields=["session", "status"], name="execreq_session_status_idx"),
        ]

    def __str__(self):
        return f"{self.action} / {self.status}"


class ApprovalRecord(models.Model):
    """Registro de aprovação humana para ações sensíveis."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    execution_request = models.ForeignKey(
        ExecutionRequest,
        on_delete=models.CASCADE,
        related_name="approvals",
        verbose_name="Pedido de execução",
    )
    approver = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        related_name="approvals_given",
        verbose_name="Aprovador",
    )
    approved = models.BooleanField("Aprovado", default=False)
    reason = models.TextField("Motivo", blank=True)
    created_at = models.DateTimeField("Criado em", auto_now_add=True)

    class Meta:
        verbose_name = "Registro de aprovação"
        verbose_name_plural = "Registros de aprovação"

    def __str__(self):
        return f"{self.execution_request_id} / {self.approved}"


class ExecutionAuditRecord(models.Model):
    """Evidência final de execução para auditoria e compliance."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    execution_request = models.ForeignKey(
        ExecutionRequest,
        on_delete=models.CASCADE,
        related_name="audit_records",
        verbose_name="Pedido de execução",
    )
    outcome = models.CharField("Resultado", max_length=30, default="completed")
    details = models.JSONField("Detalhes", default=dict, blank=True)
    masked_data = models.JSONField("Dados mascarados", default=dict, blank=True)
    created_at = models.DateTimeField("Criado em", auto_now_add=True)

    class Meta:
        verbose_name = "Registro de auditoria"
        verbose_name_plural = "Registros de auditoria"

    def __str__(self):
        return f"{self.execution_request_id} / {self.outcome}"


# ── Sinal: instalar MCPs base do sistema ao criar um novo tenant ─────────────
from django.db.models.signals import post_save  # noqa: E402
from django.dispatch import receiver  # noqa: E402


@receiver(post_save, sender=Tenant)
def instalar_mcps_base_do_sistema(sender, instance, created, **kwargs):
    """Ao criar um novo Tenant, instala os presets MCP marcados como
    ``is_system_base=True`` no departamento ``Geral`` (ou primeiro depto).

    Isso garante que a biblioteca de MCPs do Batente esteja disponível
    imediatamente apos o setup, sem comando manual.
    """
    if not created:
        return

    from mcp_hub.models import McpPreset, McpServerConnector

    # Garante que exista um departamento "Geral" no tenant novo.
    depto = (
        Department.objects.filter(tenant=instance, name="Geral").first()
        or Department.objects.filter(tenant=instance).first()
    )
    if depto is None:
        return

    presets_base = McpPreset.objects.filter(is_active=True, is_system_base=True)
    for preset in presets_base:
        McpServerConnector.objects.get_or_create(
            tenant=instance,
            department=depto,
            preset_origin=preset,
            defaults={
                "name": preset.nome,
                "transport_type": preset.transport_type,
                "command": preset.command,
                "args": preset.args,
                "endpoint_url": preset.endpoint_url,
                "user_config": {},
                "health_status": "unknown",
                "is_active": True,
            },
        )
