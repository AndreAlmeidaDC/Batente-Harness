# TRACE: 008-alta-coesao-baixo-acoplamento | Skill, SkillVersion, AgentSkill, Catalog | sha256:11bb9b57
"""Modelos da app skills — catálogo de skills reutilizáveis.

Skill: catálogo do tenant (empresa ou departamento).
AgentSkill: pivot AgentTemplate ↔ Skill com vínculo e hierarquia.
SkillVersion: snapshot a cada compilação para rollback.
SkillAuditEvent: trilha de auditoria do ciclo de vida.
"""

import uuid

from django.db import models
from django.utils import timezone

from agente_runtime.models import AgentTemplate
from multi_tenant.models import Employee


class Skill(models.Model):
    """Skill reutilizável do catálogo do tenant.

    Hierarquia: empresa (department=null) → departamento → agente.
    """

    CATEGORIAS = (
        ("comunicacao", "Comunicação"),
        ("dados", "Dados"),
        ("office", "Office"),
        ("gestao", "Gestão"),
        ("custom", "Custom"),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(
        "multi_tenant.Tenant",
        on_delete=models.CASCADE,
        related_name="skills",
        verbose_name="Tenant",
    )
    department = models.ForeignKey(
        "multi_tenant.Department",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="skills",
        verbose_name="Departamento",
        help_text="Null = escopo empresa (visível para todos)",
    )
    nome = models.CharField("Nome da skill", max_length=200)
    descricao = models.TextField("Descrição", blank=True)
    categoria = models.CharField(
        "Categoria",
        max_length=50,
        choices=CATEGORIAS,
        default="custom",
    )
    skill_markdown = models.TextField(
        "SKILL.md",
        help_text="Conteúdo completo no formato Anthropic (frontmatter + markdown)",
    )
    tags = models.JSONField("Tags", default=list, blank=True)
    is_system = models.BooleanField(
        "Skill de sistema",
        default=False,
        help_text="Skills de sistema não podem ser editadas, desativadas ou excluídas por usuários comuns",
    )
    criado_por = models.ForeignKey(
        Employee,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="skills_criadas",
        verbose_name="Criado por",
    )
    created_at = models.DateTimeField("Criado em", auto_now_add=True)
    updated_at = models.DateTimeField("Atualizado em", auto_now=True)
    versao = models.CharField("Versão", max_length=20, default="1.0.0")
    dependencias = models.JSONField(
        "Dependências (requirements)",
        default=list,
        blank=True,
        help_text="Lista de dependências Python (ex: ['pandas>=2.0', 'requests']).",
    )
    autor = models.CharField("Autor", max_length=200, blank=True, default="")
    fonte_externa = models.URLField("Fonte externa (URL)", blank=True, default="")
    checksum_sha256 = models.CharField(
        "Checksum SHA-256",
        max_length=64,
        blank=True,
        default="",
        help_text="Checksum do arquivo .zip original para verificação de integridade.",
    )

    class Meta:
        verbose_name = "Skill"
        verbose_name_plural = "Skills"
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "nome"],
                name="unique_skill_name_per_tenant",
            ),
        ]

    def __str__(self):
        return f"{self.nome} ({self.get_categoria_display()})"


class AgentSkill(models.Model):
    """Pivot entre AgentTemplate e Skill com vínculo e hierarquia."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    agent_template = models.ForeignKey(
        AgentTemplate,
        on_delete=models.CASCADE,
        related_name="skill_links",
        verbose_name="Agente",
    )
    skill = models.ForeignKey(
        Skill,
        on_delete=models.PROTECT,
        related_name="agent_links",
        verbose_name="Skill",
    )
    ativa = models.BooleanField("Ativa", default=True)
    is_primary = models.BooleanField(
        "Primária",
        default=False,
        help_text="Define persona e blueprint do agente",
    )
    created_at = models.DateTimeField(
        "Criado em",
        default=timezone.now,
    )

    class Meta:
        verbose_name = "Vínculo agente-skill"
        verbose_name_plural = "Vínculos agente-skill"
        constraints = [
            models.UniqueConstraint(
                fields=["agent_template", "skill"],
                name="unique_agent_skill_link",
            ),
            models.UniqueConstraint(
                fields=["agent_template"],
                condition=models.Q(is_primary=True),
                name="unique_primary_per_agent",
            ),
        ]

    def __str__(self):
        return f"{self.agent_template.name} → {self.skill.nome}"


class SkillVersion(models.Model):
    """Snapshot de uma skill a cada compilação para rollback."""

    id = models.BigAutoField(primary_key=True)
    skill = models.ForeignKey(
        Skill,
        on_delete=models.CASCADE,
        related_name="versions",
        verbose_name="Skill",
    )
    version_number = models.PositiveIntegerField("Número da versão")
    skill_markdown = models.TextField("SKILL.md snapshot")
    gates_snapshot = models.JSONField("Gates snapshot", default=list, blank=True)
    compiled_spec = models.JSONField("AgentSpec compilado", default=dict, blank=True)
    criado_por = models.ForeignKey(
        Employee,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="skill_versions",
        verbose_name="Criado por",
    )
    created_at = models.DateTimeField("Criado em", auto_now_add=True)

    class Meta:
        verbose_name = "Versão da skill"
        verbose_name_plural = "Versões da skill"
        constraints = [
            models.UniqueConstraint(
                fields=["skill", "version_number"],
                name="unique_skill_version",
            ),
        ]

    def __str__(self):
        return f"{self.skill.nome} v{self.version_number}"


class SkillAuditEvent(models.Model):
    """Registro de ações sobre skills para rastreabilidade."""

    ACTIONS = (
        ("skill_criada", "Criação"),
        ("skill_atualizada", "Atualização"),
        ("skill_deletada", "Exclusão"),
        ("skill_linkada", "Vínculo a agente"),
        ("skill_deslinkada", "Desvínculo"),
        ("skill_compilada", "Compilação"),
        ("skill_ativa_toggle", "Toggle ativa"),
        ("skill_primaria_toggle", "Toggle primária"),
        ("skill_importada", "Importação"),
        ("skill_exportada", "Exportação"),
        ("skill_rollback", "Rollback versão"),
        ("skill_analisada", "Análise de segurança"),
    )

    id = models.BigAutoField(primary_key=True)
    skill_id = models.UUIDField("Skill ID")
    agent_template_id = models.UUIDField("Agente ID", null=True, blank=True)
    action = models.CharField("Ação", max_length=30, choices=ACTIONS)
    before_snapshot = models.JSONField("Snapshot antes", default=dict, blank=True)
    after_snapshot = models.JSONField("Snapshot depois", default=dict, blank=True)
    employee = models.ForeignKey(
        Employee,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="skill_audit_events",
        verbose_name="Funcionário",
    )
    created_at = models.DateTimeField("Criado em", auto_now_add=True)

    class Meta:
        verbose_name = "Evento de auditoria de skill"
        verbose_name_plural = "Eventos de auditoria de skills"
        indexes = [
            models.Index(fields=["skill_id", "action"]),
            models.Index(fields=["created_at"]),
        ]

    def __str__(self):
        return f"{self.get_action_display()} skill {self.skill_id}"


class SkillBundle(models.Model):
    """Arquivo associado a uma skill (scripts, referencias, templates, configs, etc).

    Suporta armazenamento de arquivos binários enviados via .zip ou upload
    individual. O campo ``conteudo`` é mantido para leitura rápida de arquivos
    de texto; arquivos binários devem ser lidos diretamente do ``arquivo``.
    """

    FILE_TYPES = (
        ("script", "Script"),
        ("reference", "Referencia"),
        ("template", "Template"),
        ("config", "Configuracao"),
        ("data", "Dados"),
        ("binary", "Binario"),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    skill = models.ForeignKey(Skill, on_delete=models.CASCADE, related_name="bundles")
    caminho = models.CharField("Caminho relativo", max_length=500)
    conteudo = models.TextField("Conteudo (texto)", blank=True, default="")
    arquivo = models.FileField(
        "Arquivo",
        upload_to="skills/%Y/%m/%d/",
        blank=True,
        null=True,
        help_text="Arquivo binário ou texto armazenado no storage.",
    )
    file_type = models.CharField("Tipo", max_length=20, choices=FILE_TYPES, default="script")
    tamanho_bytes = models.PositiveIntegerField("Tamanho (bytes)", default=0)
    created_at = models.DateTimeField("Criado em", auto_now_add=True)

    class Meta:
        verbose_name = "Bundle de skill"
        verbose_name_plural = "Bundles de skill"
        unique_together = [("skill", "caminho")]

    def __str__(self):
        return f"{self.skill.nome}/{self.caminho}"

    def ler_conteudo(self) -> str:
        """Retorna o conteúdo do bundle como texto.

        Prioriza o arquivo no storage; fallbacks para o campo ``conteudo``.
        """
        if self.arquivo:
            try:
                with self.arquivo.open("r", encoding="utf-8") as f:
                    return f.read()
            except Exception:  # noqa: BLE001
                pass
        return self.conteudo or ""


class CatalogCategory(models.Model):
    """Categoria do catálogo de agentes."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    nome = models.CharField("Nome", max_length=100)
    slug = models.SlugField("Slug", unique=True)
    descricao = models.TextField("Descrição", blank=True)
    icone = models.CharField("Ícone", max_length=50, help_text="Nome do ícone Lucide")
    tenant = models.ForeignKey(
        "multi_tenant.Tenant",
        on_delete=models.CASCADE,
        related_name="catalog_categories",
        verbose_name="Tenant",
    )
    created_at = models.DateTimeField("Criado em", auto_now_add=True)

    class Meta:
        verbose_name = "Categoria do catálogo"
        verbose_name_plural = "Categorias do catálogo"
        ordering = ["nome"]

    def __str__(self):
        return self.nome


class AgentCatalogEntry(models.Model):
    """Entrada no catálogo de agentes.

    Representa um template de agente compartilhável
    com controle de permissão por nível.
    """

    NIVEIS = (
        ("public", "Público"),
        ("enterprise", "Corporativo"),
        ("department", "Departamento"),
        ("private", "Privado"),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    nome = models.CharField("Nome", max_length=200)
    descricao = models.TextField("Descrição")
    nivel = models.CharField("Nível", max_length=20, choices=NIVEIS, default="enterprise")
    tags = models.JSONField("Tags", default=list, blank=True)
    template = models.ForeignKey(
        "agente_runtime.AgentTemplate",
        on_delete=models.CASCADE,
        related_name="catalog_entries",
        verbose_name="Template",
    )
    autor = models.ForeignKey(
        Employee,
        on_delete=models.PROTECT,
        related_name="catalog_entries",
        verbose_name="Autor",
    )
    downloads = models.PositiveIntegerField("Downloads", default=0)
    rating = models.FloatField("Avaliação", default=0)
    created_at = models.DateTimeField("Criado em", auto_now_add=True)
    updated_at = models.DateTimeField("Atualizado em", auto_now=True)
    tenant = models.ForeignKey(
        "multi_tenant.Tenant",
        on_delete=models.CASCADE,
        related_name="catalog_entries",
        verbose_name="Tenant",
    )

    class Meta:
        verbose_name = "Entrada do catálogo"
        verbose_name_plural = "Entradas do catálogo"
        ordering = ["-downloads", "-rating"]

    def __str__(self):
        return f"{self.nome} ({self.get_nivel_display()})"
