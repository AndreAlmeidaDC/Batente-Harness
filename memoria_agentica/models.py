# TRACE: 008-alta-coesao-baixo-acoplamento | Modelos de memória agêntica de longo prazo. | sha256:d8da53ff
# TRACE: 008-alta-coesao-baixo-acoplamento | Modelos de memória agêntica. | sha256:pendente
"""Modelos de memória agêntica de longo prazo.

Modelos espelho para auditoria e consulta rápida. EpochDB é a fonte da
verdade para conteúdo vetorial/grafo; estes modelos são espelhos Django.
"""

from __future__ import annotations

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import CheckConstraint, Q

from agente_runtime.models import AgentSession, AgentTemplate
from multi_tenant.models import Department, Tenant


class ConfiguracaoMemoria(models.Model):
    """Configuração de memória por escopo (exatamente um preenchido)."""

    tenant = models.ForeignKey(
        Tenant,
        null=True,
        on_delete=models.CASCADE,
        related_name="configuracoes_memoria",
        verbose_name="Tenant",
    )
    department = models.ForeignKey(
        Department,
        null=True,
        on_delete=models.CASCADE,
        related_name="configuracoes_memoria",
        verbose_name="Departamento",
    )
    agente = models.ForeignKey(
        AgentTemplate,
        null=True,
        on_delete=models.CASCADE,
        related_name="configuracoes_memoria",
        verbose_name="Agente",
    )
    usuario = models.ForeignKey(
        "auth.User",
        null=True,
        on_delete=models.CASCADE,
        related_name="configuracoes_memoria",
        verbose_name="Usuário",
    )

    # Camadas habilitadas
    working_habilitado = models.BooleanField(default=True)
    episodic_habilitado = models.BooleanField(default=True)
    semantic_habilitado = models.BooleanField(default=True)
    procedural_habilitado = models.BooleanField(default=True)

    # Compartilhamento
    compartilhar_com_superiores = models.BooleanField(default=True)
    compartilhar_com_inferiores = models.BooleanField(default=False)
    permitir_memoria_entre_usuarios = models.BooleanField(default=False)

    # Dreaming
    dreaming_habilitado = models.BooleanField(default=True)
    dreaming_frequencia = models.CharField(
        max_length=20,
        choices=[("diario", "Diário"), ("semanal", "Semanal"), ("manual", "Manual")],
        default="diario",
    )
    dreaming_revisao_humana = models.BooleanField(default=True)
    dreaming_budget_tokens = models.IntegerField(default=50000)

    # Limites
    max_notas_por_escopo = models.IntegerField(default=1000)
    max_episodios_por_sessao = models.IntegerField(default=100)
    retencao_episodios_dias = models.IntegerField(default=90)
    retencao_notas_dias = models.IntegerField(default=365)
    min_confianca_injecao = models.FloatField(default=0.3)
    max_itens_injecao = models.IntegerField(default=10)
    max_tokens_injecao = models.IntegerField(default=1200)

    # Privacidade
    anonimizar_dados_sensiveis = models.BooleanField(default=True)

    # Descontinuação controlada da trilha legada por escopo/tenant
    legado_leitura_habilitado = models.BooleanField(
        default=True,
        verbose_name="Leitura de memória legada habilitada",
    )

    # Timestamps
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Configuração de memória"
        verbose_name_plural = "Configurações de memória"
        constraints = [
            CheckConstraint(
                condition=(
                    Q(
                        tenant__isnull=False,
                        department__isnull=True,
                        agente__isnull=True,
                        usuario__isnull=True,
                    )
                    | Q(
                        tenant__isnull=True,
                        department__isnull=False,
                        agente__isnull=True,
                        usuario__isnull=True,
                    )
                    | Q(
                        tenant__isnull=True,
                        department__isnull=True,
                        agente__isnull=False,
                        usuario__isnull=True,
                    )
                    | Q(
                        tenant__isnull=True,
                        department__isnull=True,
                        agente__isnull=True,
                        usuario__isnull=False,
                    )
                ),
                name="exatamente_um_escopo_memoria",
            ),
        ]

    def clean(self):
        """Validação de aplicação: exatamente um escopo preenchido."""
        preenchidos = sum(
            1
            for campo in ("tenant", "department", "agente", "usuario")
            if getattr(self, campo, None) is not None
        )
        if preenchidos != 1:
            raise ValidationError(
                "ConfiguracaoMemoria deve ter exatamente um escopo preenchido "
                "(tenant, department, agente ou usuario)."
            )
        if not (0.0 <= float(self.min_confianca_injecao) <= 1.0):
            raise ValidationError("min_confianca_injecao deve estar entre 0 e 1.")
        if not (1 <= int(self.max_itens_injecao) <= 50):
            raise ValidationError("max_itens_injecao deve estar entre 1 e 50.")
        if not (100 <= int(self.max_tokens_injecao) <= 8000):
            raise ValidationError("max_tokens_injecao deve estar entre 100 e 8000.")
        super().clean()

    def __str__(self):
        escopo = self.tenant or self.department or self.agente or self.usuario
        return f"Memória {escopo}"


class MemoriaNota(models.Model):
    """Espelho Django de notas semânticas (Camada 3 - Semantic)."""

    TIPOS = [
        ("fato", "Fato"),
        ("preferencia", "Preferência"),
        ("regra", "Regra"),
        ("erro", "Erro"),
        ("correcao", "Correção"),
        ("procedimento", "Procedimento"),
    ]

    FONTES = [
        ("correcao_usuario", "Correção do usuário"),
        ("feedback_thumbs", "Feedback 👍/👎"),
        ("dreaming", "Dreaming (offline)"),
        ("inferido", "Inferido pelo agente"),
        ("manual", "Manual (admin)"),
        ("migracao_legado", "Migração de memória legada"),
    ]

    tenant = models.ForeignKey(
        Tenant,
        on_delete=models.CASCADE,
        related_name="memoria_notas",
        verbose_name="Tenant",
    )
    department = models.ForeignKey(
        Department,
        null=True,
        on_delete=models.CASCADE,
        related_name="memoria_notas",
        verbose_name="Departamento",
    )
    agente = models.ForeignKey(
        AgentTemplate,
        null=True,
        on_delete=models.CASCADE,
        related_name="memoria_notas",
        verbose_name="Agente",
    )
    usuario = models.ForeignKey(
        "auth.User",
        null=True,
        on_delete=models.CASCADE,
        related_name="memoria_notas",
        verbose_name="Usuário",
    )

    tipo = models.CharField(max_length=30, choices=TIPOS, verbose_name="Tipo")
    conteudo = models.TextField(verbose_name="Conteúdo")
    confianca = models.FloatField(default=0.5, verbose_name="Confiança")
    verificado = models.BooleanField(default=False, verbose_name="Verificado")
    tags = models.JSONField(default=list, verbose_name="Tags")
    entidades = models.JSONField(default=list, verbose_name="Entidades")

    # EpochDB reference
    epochdb_id = models.CharField(max_length=64, null=True, blank=True, verbose_name="ID EpochDB")
    superseded_by = models.ForeignKey(
        "self",
        null=True,
        on_delete=models.SET_NULL,
        related_name="supersede_para",
        verbose_name="Substituído por",
    )
    expirada = models.BooleanField(default=False, verbose_name="Expirada")
    quarentenada = models.BooleanField(default=False, verbose_name="Em quarentena")

    # Proveniência
    fonte = models.CharField(max_length=30, choices=FONTES, verbose_name="Fonte")
    sessao_origem = models.ForeignKey(
        AgentSession,
        null=True,
        on_delete=models.SET_NULL,
        related_name="memoria_notas",
        verbose_name="Sessão de origem",
    )

    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)
    expira_em = models.DateTimeField(null=True, blank=True, verbose_name="Expira em")

    class Meta:
        verbose_name = "Nota de memória"
        verbose_name_plural = "Notas de memória"
        indexes = [
            models.Index(fields=["tenant", "criado_em"], name="mem_nota_tenant_criado_idx"),
        ]
        ordering = ["-criado_em"]

    def __str__(self):
        return f"{self.tipo} / {self.conteudo[:50]}"


class DreamingJob(models.Model):
    """Registro de execução do dreaming (offline)."""

    STATUS_CHOICES = [
        ("pendente", "Pendente"),
        ("rodando", "Rodando"),
        ("concluido", "Concluído"),
        ("falhou", "Falhou"),
        ("aguardando_aprovacao", "Aguardando aprovação"),
    ]

    tenant = models.ForeignKey(
        Tenant,
        on_delete=models.CASCADE,
        related_name="dreaming_jobs",
        verbose_name="Tenant",
    )
    department = models.ForeignKey(
        Department,
        null=True,
        on_delete=models.CASCADE,
        related_name="dreaming_jobs",
        verbose_name="Departamento",
    )
    agente = models.ForeignKey(
        AgentTemplate,
        null=True,
        on_delete=models.CASCADE,
        related_name="dreaming_jobs",
        verbose_name="Agente",
    )
    usuario = models.ForeignKey(
        "auth.User",
        null=True,
        on_delete=models.CASCADE,
        related_name="dreaming_jobs",
        verbose_name="Usuário",
    )

    status = models.CharField(
        max_length=30,
        choices=STATUS_CHOICES,
        default="pendente",
        verbose_name="Status",
    )
    sessoes_analisadas = models.IntegerField(default=0, verbose_name="Sessões analisadas")
    notas_criadas = models.IntegerField(default=0, verbose_name="Notas criadas")
    notas_corrigidas = models.IntegerField(default=0, verbose_name="Notas corrigidas")
    notas_consolidadas = models.IntegerField(default=0, verbose_name="Notas consolidadas")
    notas_promovidas = models.IntegerField(default=0, verbose_name="Notas promovidas")
    notas_expiradas = models.IntegerField(default=0, verbose_name="Notas expiradas")
    procedimentos_extraidos = models.IntegerField(default=0, verbose_name="Procedimentos extraídos")
    representacoes_atualizadas = models.IntegerField(
        default=0, verbose_name="Representações atualizadas"
    )
    tokens_consumidos = models.IntegerField(default=0, verbose_name="Tokens consumidos")

    iniciado_em = models.DateTimeField(null=True, blank=True, verbose_name="Iniciado em")
    concluido_em = models.DateTimeField(null=True, blank=True, verbose_name="Concluído em")
    erro = models.TextField(null=True, blank=True, verbose_name="Erro")
    criado_em = models.DateTimeField(auto_now_add=True)

    # Mudanças propostas (para revisão humana)
    mudancas_propostas = models.JSONField(null=True, blank=True, verbose_name="Mudanças propostas")
    aprovado_por = models.ForeignKey(
        "auth.User",
        null=True,
        on_delete=models.SET_NULL,
        related_name="dreaming_aprovacoes",
        verbose_name="Aprovado por",
    )
    aprovado_em = models.DateTimeField(null=True, blank=True, verbose_name="Aprovado em")

    class Meta:
        verbose_name = "Job de dreaming"
        verbose_name_plural = "Jobs de dreaming"
        indexes = [
            models.Index(fields=["tenant", "status", "criado_em"], name="dream_job_ts_idx"),
        ]
        ordering = ["-criado_em"]

    def __str__(self):
        return f"Dreaming {self.status} / {self.tenant_id}"


class SessaoMemoria(models.Model):
    """Vínculo entre sessão e memórias usadas/criadas."""

    ACOES = [
        ("lida", "Lida"),
        ("criada", "Criada"),
        ("corrigida", "Corrigida"),
        ("verificada", "Verificada"),
        ("rejeitada", "Rejeitada"),
        ("promovida", "Promovida"),
        ("expirada", "Expirada"),
    ]

    session = models.ForeignKey(
        AgentSession,
        on_delete=models.CASCADE,
        related_name="sessoes_memoria",
        verbose_name="Sessão",
    )
    nota = models.ForeignKey(
        MemoriaNota,
        null=True,
        on_delete=models.CASCADE,
        related_name="sessoes_memoria",
        verbose_name="Nota",
    )
    procedimento_id = models.CharField(
        max_length=64,
        null=True,
        blank=True,
        verbose_name="ID do procedimento (EpochDB SKILL)",
    )
    acao = models.CharField(max_length=30, choices=ACOES, verbose_name="Ação")
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Sessão de memória"
        verbose_name_plural = "Sessões de memória"
        indexes = [
            models.Index(fields=["session", "acao"], name="sess_mem_sess_acao_idx"),
        ]
        ordering = ["-timestamp"]

    def __str__(self):
        return f"{self.session_id} / {self.acao}"


class MemoriaGovernancaEvento(models.Model):
    """Recibo persistido de ações de governança/DSAR da memória."""

    tenant = models.ForeignKey(
        Tenant,
        on_delete=models.CASCADE,
        related_name="memoria_governanca_eventos",
        verbose_name="Tenant",
    )
    acao = models.CharField(max_length=64, verbose_name="Ação")
    escopo = models.CharField(max_length=32, blank=True, default="", verbose_name="Escopo")
    alvo_id = models.CharField(max_length=64, blank=True, default="", verbose_name="ID alvo")
    django_removidos = models.IntegerField(default=0, verbose_name="Removidos no Django")
    epochdb_removidos = models.IntegerField(default=0, verbose_name="Removidos no EpochDB")
    hard = models.BooleanField(default=False, verbose_name="Hard delete")
    detalhes = models.JSONField(default=dict, blank=True, verbose_name="Detalhes")
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Evento de governança de memória"
        verbose_name_plural = "Eventos de governança de memória"
        indexes = [
            models.Index(fields=["tenant", "criado_em"], name="mem_gov_tenant_criado_idx"),
        ]
        ordering = ["-criado_em"]

    def __str__(self):
        return f"{self.acao} / {self.tenant_id}"
