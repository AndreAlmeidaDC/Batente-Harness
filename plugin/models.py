import uuid

from django.db import models
from django.utils import timezone


class Plugin(models.Model):
    """Modelo principal que representa um plugin instalado no harness."""

    STATUS_CHOICES = [
        ("INSTALLED", "Instalado"),
        ("ACTIVE", "Ativo"),
        ("INACTIVE", "Inativo"),
        ("ERROR", "Erro"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255, unique=True, help_text="Nome único do plugin")
    display_name = models.CharField(max_length=255, blank=True, help_text="Nome para exibição")
    version = models.CharField(max_length=50, help_text="Versão semântica (ex: 1.0.0)")
    description = models.TextField(blank=True, help_text="Descrição do plugin")
    author = models.CharField(max_length=255, blank=True, help_text="Autor do plugin")
    homepage = models.URLField(blank=True, help_text="URL do homepage do plugin")
    license = models.CharField(max_length=50, blank=True, help_text="Licença do plugin")
    harness_min_version = models.CharField(
        max_length=50, blank=True, help_text="Versão mínima do harness exigida"
    )

    # Manifest original do Claude Code (JSON completo)
    manifest_json = models.JSONField(
        default=dict, help_text="Manifest.json original do plugin"
    )

    # Status e controle
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="INSTALLED")
    is_enabled = models.BooleanField(default=True, help_text="Habilitado globalmente")

    # Metadados
    installed_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)
    activated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "Plugin"
        verbose_name_plural = "Plugins"

    def __str__(self):
        return f"{self.name} v{self.version} ({self.get_status_display()})"

    def activate(self):
        """Ativa o plugin."""
        self.status = "ACTIVE"
        self.activated_at = timezone.now()
        self.save(update_fields=["status", "activated_at", "updated_at"])

    def deactivate(self):
        """Desativa o plugin."""
        self.status = "INACTIVE"
        self.save(update_fields=["status", "updated_at"])


class PluginComponent(models.Model):
    """Componentes que compõem um plugin (skills, hooks, mcp_servers)."""

    COMPONENT_TYPES = [
        ("skill", "Skill"),
        ("tool", "Tool"),
        ("hook", "Hook"),
        ("mcp_server", "MCP Server"),
        ("agent", "Agent"),
        ("command", "Command"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    plugin = models.ForeignKey(
        Plugin, on_delete=models.CASCADE, related_name="components"
    )
    component_type = models.CharField(max_length=20, choices=COMPONENT_TYPES)
    name = models.CharField(max_length=255, help_text="Nome do componente")
    description = models.TextField(blank=True, help_text="Descrição do componente")

    # Configuração específica do componente (JSON)
    config = models.JSONField(default=dict, blank=True)

    # Para skills: caminho relativo do SKILL.md
    skill_path = models.CharField(max_length=500, blank=True)

    # Para hooks: evento que dispara o hook
    hook_event = models.CharField(max_length=100, blank=True)

    # Para MCP servers: configuração do servidor
    mcp_config = models.JSONField(default=dict, blank=True)

    # Para tools: configuração da ferramenta (function_path, schema, etc.)
    tool_config = models.JSONField(
        default=dict, blank=True,
        help_text="Config da tool: {'module': 'plugins.foo.tools.bar', 'function': 'baz', 'schema': {...}}",
    )

    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["component_type", "name"]
        unique_together = ["plugin", "component_type", "name"]
        verbose_name = "Componente do Plugin"
        verbose_name_plural = "Componentes do Plugin"

    def __str__(self):
        return f"{self.plugin.name}:{self.component_type}:{self.name}"


class PluginTenantConfig(models.Model):
    """Configuração de um plugin por tenant (ativação, config custom)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    plugin = models.ForeignKey(
        Plugin, on_delete=models.CASCADE, related_name="tenant_configs"
    )
    tenant = models.ForeignKey(
        "multi_tenant.Tenant", on_delete=models.CASCADE, related_name="plugin_configs"
    )
    department = models.ForeignKey(
        "multi_tenant.Department",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="plugin_configs",
    )

    is_active = models.BooleanField(default=True)
    config_override = models.JSONField(
        default=dict, blank=True, help_text="Configuração customizada por tenant"
    )

    activated_at = models.DateTimeField(default=timezone.now)
    activated_by = models.ForeignKey(
        "auth.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="plugin_activations",
    )

    class Meta:
        ordering = ["plugin", "tenant"]
        unique_together = ["plugin", "tenant", "department"]
        verbose_name = "Configuração do Plugin por Tenant"
        verbose_name_plural = "Configurações do Plugin por Tenant"

    def __str__(self):
        dept = f" / {self.department}" if self.department else ""
        return f"{self.plugin.name} @ {self.tenant}{dept}"


class PluginAuditLog(models.Model):
    """Log de auditoria para ações de plugins."""

    ACTION_CHOICES = [
        ("PLUGIN_INSTALLED", "Plugin Instalado"),
        ("PLUGIN_ACTIVATED", "Plugin Ativado"),
        ("PLUGIN_DEACTIVATED", "Plugin Desativado"),
        ("PLUGIN_UPDATED", "Plugin Atualizado"),
        ("PLUGIN_UNINSTALLED", "Plugin Desinstalado"),
        ("SKILL_INVOKED", "Skill Invocada"),
        ("HOOK_EXECUTED", "Hook Executado"),
        ("MCP_CONNECTED", "MCP Conectado"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    plugin = models.ForeignKey(
        Plugin, on_delete=models.SET_NULL, null=True, related_name="audit_logs"
    )
    tenant = models.ForeignKey(
        "multi_tenant.Tenant",
        on_delete=models.SET_NULL,
        null=True,
        related_name="plugin_audit_logs",
    )
    user = models.ForeignKey(
        "auth.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="plugin_audit_logs",
    )

    action = models.CharField(max_length=30, choices=ACTION_CHOICES)
    details = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    timestamp = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-timestamp"]
        verbose_name = "Log de Auditoria do Plugin"
        verbose_name_plural = "Logs de Auditoria do Plugin"

    def __str__(self):
        return f"{self.get_action_display()} - {self.plugin} @ {self.timestamp}"