# TRACE: 008-alta-coesao-baixo-acoplamento | Modelos do app ferramentas. | sha256:0220b7f2
"""Modelos do app ferramentas."""

import uuid

from django.db import models

from agente_runtime.models import AgentSession
from multi_tenant.models import Department, Tenant


class McpServerConnector(models.Model):
    """Conexão a um servidor MCP externo configurada pelo supervisor."""

    TRANSPORTE = (
        ("STDIO", "STDIO (processo local)"),
        ("SSE", "SSE (HTTP remoto)"),
        ("STREAMABLE_HTTP", "Streamable HTTP (OAuth)"),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(
        Tenant,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="mcp_servers",
        verbose_name="Tenant (biblioteca da empresa)",
        help_text="Quando preenchido, o servidor fica disponível na biblioteca da empresa",
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        related_name="mcp_servers",
        verbose_name="Departamento",
    )
    name = models.CharField("Nome do servidor", max_length=200)
    transport_type = models.CharField("Transporte", max_length=20, choices=TRANSPORTE)
    command = models.CharField("Comando (STDIO)", max_length=255, blank=True)
    args = models.JSONField("Argumentos", default=list, blank=True)
    endpoint_url = models.URLField("URL do endpoint (SSE)", blank=True)
    is_active = models.BooleanField("Ativo", default=True)

    class Meta:
        verbose_name = "Servidor MCP"
        verbose_name_plural = "Servidores MCP"

    def __str__(self):
        return f"{self.department.name} / {self.name}"


class McpPreset(models.Model):
    """Template pré-configurado de servidor MCP para instalação rápida."""

    CATEGORIAS = (
        ("email", "Email e Calendar"),
        ("docs", "Planilhas e Documentos"),
        ("messaging", "Mensageria"),
        ("gestao", "Gestao de Projetos"),
        ("code", "Controle de Versao"),
        ("financeiro", "Financeiro"),
        ("crm", "CRM"),
        ("busca", "Busca Web"),
        ("dados", "Banco de Dados"),
        ("infra", "Infraestrutura"),
        ("monitor", "Monitoramento"),
        ("fiscal", "Fiscal e Tributario (BR)"),
        ("juridico", "Juridico (BR)"),
        ("agro", "Agronegocio (BR)"),
        ("outros", "Outros"),
    )

    TRANSPORTE = (
        ("STDIO", "STDIO (processo local)"),
        ("SSE", "SSE (HTTP remoto)"),
        ("STREAMABLE_HTTP", "Streamable HTTP (OAuth)"),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    nome = models.CharField("Nome", max_length=200)
    descricao = models.CharField("Descrição", max_length=500, blank=True)
    categoria = models.CharField("Categoria", max_length=20, choices=CATEGORIAS)
    transport_type = models.CharField("Transporte", max_length=20, choices=TRANSPORTE)
    command = models.CharField("Comando (STDIO)", max_length=255, blank=True)
    args = models.JSONField("Argumentos", default=list, blank=True)
    endpoint_url = models.URLField("URL do endpoint (SSE)", blank=True)
    icon = models.CharField("Ícone (emoji)", max_length=10, blank=True, default="🔌")
    requires_api_key = models.BooleanField("Requer API key", default=False)
    api_key_env_var = models.CharField(
        "Variável de ambiente da API key", max_length=100, blank=True
    )
    is_active = models.BooleanField("Ativo", default=True)

    class Meta:
        verbose_name = "Preset MCP"
        verbose_name_plural = "Presets MCP"
        ordering = ["categoria", "nome"]

    def __str__(self):
        return f"{self.nome}"


class ToolCallLog(models.Model):
    """Log de chamada de ferramenta para auditoria e governanca.

    Campos de governance:
      - tool_category: classifica a origem (harness/native/builtin/rest/mcp/plugin).
      - is_harness_tool: flag rapida para queries de conformidade.
    """

    id = models.BigAutoField(primary_key=True)
    session = models.ForeignKey(
        AgentSession, on_delete=models.CASCADE, related_name="tool_calls", verbose_name="Sessão"
    )
    tool_name = models.CharField("Ferramenta", max_length=100)
    tool_category = models.CharField(
        "Categoria",
        max_length=20,
        default="builtin",
        help_text="harness | builtin | nativo | rest | mcp | plugin",
    )
    is_harness_tool = models.BooleanField(
        "Tool do Harness",
        default=False,
        help_text="True se a tool e infraestrutura obrigatoria do harness.",
    )
    args = models.JSONField("Argumentos", default=dict, blank=True)
    result_summary = models.CharField("Resumo do resultado", max_length=500, blank=True)
    status = models.CharField("Status", max_length=30, default="done")
    duration_ms = models.PositiveIntegerField("Duração (ms)", default=0)
    created_at = models.DateTimeField("Criado em", auto_now_add=True, editable=False)

    class Meta:
        verbose_name = "Chamada de ferramenta"
        verbose_name_plural = "Chamadas de ferramenta"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["tool_category", "created_at"]),
            models.Index(fields=["is_harness_tool", "created_at"]),
        ]

    def __str__(self):
        return f"{self.session_id} / {self.tool_name}"


class RestToolConfig(models.Model):
    """Configuração de tool REST criada via UI."""

    METHOD_CHOICES = (
        ("GET", "GET"),
        ("POST", "POST"),
        ("PUT", "PUT"),
        ("PATCH", "PATCH"),
        ("DELETE", "DELETE"),
    )

    AUTH_CHOICES = (
        ("none", "Nenhuma"),
        ("api_key", "API Key"),
        ("bearer", "Bearer Token"),
        ("oauth2", "OAuth2"),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(
        Tenant, on_delete=models.CASCADE, related_name="rest_tools", verbose_name="Tenant"
    )
    nome = models.CharField("Nome", max_length=200)
    descricao = models.CharField("Descrição", max_length=500, blank=True)
    method = models.CharField("Método HTTP", max_length=10, choices=METHOD_CHOICES, default="GET")
    url = models.URLField("URL do endpoint")
    headers = models.JSONField("Headers", default=dict, blank=True)
    body_template = models.TextField("Body template (JSON)", blank=True)
    auth_type = models.CharField(
        "Autenticação", max_length=20, choices=AUTH_CHOICES, default="none"
    )
    auth_header = models.CharField(
        "Header de autenticação", max_length=100, blank=True, default="Authorization"
    )
    auth_prefix = models.CharField("Prefixo do token", max_length=50, blank=True, default="Bearer")
    response_mapping = models.CharField("JSONPath para resposta", max_length=255, blank=True)
    requer_aprovacao = models.BooleanField("Requer aprovação", default=False)
    is_active = models.BooleanField("Ativo", default=True)
    created_at = models.DateTimeField("Criado em", auto_now_add=True)

    class Meta:
        verbose_name = "Tool REST"
        verbose_name_plural = "Tools REST"
        ordering = ["nome"]

    def __str__(self):
        return f"{self.method} {self.nome}"
