"""Modelos de multi-tenancy e governança do Harness Base PME.

Cada tenant (empresa) possui departamentos, funcionários e níveis de
governança. Todo o isolamento do sistema é garantido pelo
`TenantScopedManager`, que obriga o filtro por tenant/departamento.
"""

import uuid

from django.contrib.auth.models import User
from django.db import models


class TenantScopedManager(models.Manager):
    """Manager que impõe o escopo multi-tenant.

    Força que toda consulta seja filtrada por tenant (e, quando aplicável,
    por departamento), evitando vazamento entre empresas.
    """

    def tenant(self, tenant_id):
        """Filtra queryset pelo tenant informado."""
        return self.get_queryset().filter(tenant_id=tenant_id)

    def department(self, tenant_id, department_id):
        """Filtra queryset pelo departamento informado dentro do tenant."""
        return self.tenant(tenant_id).filter(department_id=department_id)


class Tenant(models.Model):
    """Empresa cliente que opera seus próprios agentes."""

    PLAN_STATUS = (
        ("ACTIVE", "Ativo"),
        ("PAST_DUE", "Pagamento em atraso"),
        ("SUSPENDED", "Suspenso"),
        ("CANCELED", "Cancelado"),
    )

    ACTIVE = "ACTIVE"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField("Nome da empresa", max_length=200)
    active_plan_status = models.CharField(
        "Status do plano", max_length=20, choices=PLAN_STATUS, default=ACTIVE
    )
    created_at = models.DateTimeField("Criado em", auto_now_add=True)
    llm_cache_enabled = models.BooleanField(
        "Cache LLM habilitado", default=True,
        help_text="Habilita cache de respostas LLM para economizar tokens"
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
    """Departamento dentro de um tenant."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(
        Tenant, on_delete=models.PROTECT, related_name="departments", verbose_name="Tenant"
    )
    name = models.CharField("Nome do departamento", max_length=200)
    description = models.TextField("Descrição", blank=True)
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
            models.UniqueConstraint(
                fields=["tenant", "name"], name="unique_department_per_tenant"
            )
        ]

    def __str__(self):
        return f"{self.tenant.name} / {self.name}"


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
        "GovernanceLevel", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="employees", verbose_name="Nível de governança",
        help_text="Nível de permissões deste funcionário.",
    )
    is_department_admin = models.BooleanField(
        "Admin do departamento", default=False, help_text="Pode supervisionar agentes do departamento"
    )
    is_tenant_admin = models.BooleanField(
        "Super Admin do tenant", default=False, help_text="Dono da empresa: governa departamentos, usuários e billing"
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


class GovernanceLevel(models.Model):
    """Nível de governança customizado criado pelo super admin.

    As permissões são booleanas explícitas, cada uma descrevendo o que o
    nível permite fazer na atuação dos agentes da empresa.
    """

    PERMISSOES = (
        ("pode_criar_agentes", "Criar agentes", "Permite criar e configurar novos agentes no designer."),
        ("pode_gerenciar_departamentos", "Gerenciar departamentos", "Permite criar, editar e excluir departamentos e presets."),
        ("pode_gerenciar_usuarios", "Gerenciar usuários", "Permite criar funcionários e definir seus papéis e permissões."),
        ("pode_executar_rotinas", "Executar tarefas rotineiras", "Permite criar e executar tarefas rotineiras (temporizador e gatilhos)."),
        ("pode_ver_auditoria", "Ver auditoria", "Permite consultar custos, trace e eventos de segurança dos agentes."),
        ("pode_gerenciar_billing", "Gerenciar billing", "Permite configurar modelos LLM, chaves BYOK, planos e faturas."),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(
        Tenant, on_delete=models.CASCADE, related_name="governance_levels", verbose_name="Tenant"
    )
    name = models.CharField("Nome do nível", max_length=100)
    pode_criar_agentes = models.BooleanField(
        "Criar agentes", default=False,
        help_text="Permite criar e configurar novos agentes no designer.",
    )
    pode_gerenciar_departamentos = models.BooleanField(
        "Gerenciar departamentos", default=False,
        help_text="Permite criar, editar e excluir departamentos e presets.",
    )
    pode_gerenciar_usuarios = models.BooleanField(
        "Gerenciar usuários", default=False,
        help_text="Permite criar funcionários e definir seus papéis e permissões.",
    )
    pode_executar_rotinas = models.BooleanField(
        "Executar tarefas rotineiras", default=False,
        help_text="Permite criar e executar tarefas rotineiras (temporizador e gatilhos).",
    )
    pode_ver_auditoria = models.BooleanField(
        "Ver auditoria", default=False,
        help_text="Permite consultar custos, trace e eventos de segurança dos agentes.",
    )
    pode_gerenciar_billing = models.BooleanField(
        "Gerenciar billing", default=False,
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
            (campo, label, desc)
            for campo, label, desc in self.PERMISSOES
            if getattr(self, campo)
        ]