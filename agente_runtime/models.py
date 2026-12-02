# TRACE: 008-alta-coesao-baixo-acoplamento | Modelos de runtime do agente do Harness Base PME. | sha256:e5d4a956
"""Modelos de runtime do agente do Harness Base PME.

Representam os templates de agente (designer no-code) e as sessões de
execução com estado persistido a cada passo.
"""

import uuid

from django.db import models

from multi_tenant.models import Department, Employee, Tenant


class AgentTemplate(models.Model):
    """Template de agente criado pelo supervisor no designer no-code."""

    LIFE_STATUS = (
        ("RASCUNHO", "Rascunho"),
        ("PRONTO", "Pronto (dorme até ativação)"),
        ("ATIVO", "Ativo"),
        ("PAUSADO", "Pausado"),
        ("DESATIVADO", "Desativado"),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        related_name="agent_templates",
        verbose_name="Departamento",
    )
    name = models.CharField("Nome do agente", max_length=200)
    role = models.CharField("Cargo", max_length=200, blank=True)
    objetivos = models.TextField(
        "Objetivos do agente",
        blank=True,
        help_text="Descricao do que o agente deve fazer, suas metas e responsabilidades.",
    )
    employee = models.ForeignKey(
        Employee,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="owned_agents",
        verbose_name="Funcionário dono",
        help_text="Vínculo opcional a um funcionário dono do agente",
    )
    agente_gestor = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="subagentes",
        verbose_name="Agente gestor",
        help_text="Agente gestor ao qual este colaborador se reporta (sub-agente).",
    )
    modo = models.CharField(
        "Modo de execução",
        max_length=20,
        choices=(
            ("chat", "Chat conversacional"),
            ("executor", "Executor (rotinas/fluxos)"),
        ),
        default="chat",
    )
    mcp_servers = models.ManyToManyField(
        "mcp_hub.McpServerConnector",
        blank=True,
        related_name="agents",
        verbose_name="Servidores MCP",
    )
    plugins = models.ManyToManyField(
        "plugin.Plugin",
        blank=True,
        related_name="agents",
        verbose_name="Plugins",
        help_text="Plugins Claude Code vinculados a este agente (opcional)",
    )
    persona_prompt = models.TextField("Prompt de persona", blank=True)
    skill_markdown_file = models.CharField("Arquivo SKILL.md", max_length=255, blank=True)
    blueprint = models.CharField(
        "Kit (blueprint)", max_length=100, default="react_loop", blank=True
    )
    tool_allowlist = models.JSONField("Ferramentas permitidas", default=list, blank=True)
    rag_camadas = models.JSONField(
        "Camadas de conhecimento (RAG)",
        default=list,
        blank=True,
        help_text="Camadas de recuperação: agente, departamento, empresa",
    )
    output_schema = models.JSONField("Schema de saída", default=dict, blank=True)
    gates_config = models.JSONField("Gates determinísticos", default=dict, blank=True)
    nivel_risco = models.CharField(
        "Nível de risco (PL 2338/2023)",
        max_length=10,
        choices=(
            ("baixo", "Baixo"),
            ("medio", "Médio"),
            ("alto", "Alto"),
            ("critico", "Crítico"),
        ),
        blank=True,
        help_text="Classificação de risco do agente, registrada e auditável.",
    )
    classificado_em = models.DateTimeField(
        "Classificado em",
        null=True,
        blank=True,
        help_text="Data/hora da última classificação de risco.",
    )
    spec_json = models.JSONField("AgentSpec serializado", default=dict, blank=True)
    model_config = models.ForeignKey(
        "billing_byok.TenantModelConfig",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="agent_templates",
        verbose_name="Modelo LLM",
    )
    life_status = models.CharField(
        "Ciclo de vida", max_length=30, choices=LIFE_STATUS, default="PRONTO"
    )
    is_active = models.BooleanField("Ativo", default=True)
    created_by = models.ForeignKey(
        Employee,
        on_delete=models.SET_NULL,
        null=True,
        related_name="created_agents",
        verbose_name="Criado por",
    )
    compiled_at = models.DateTimeField(
        "Ultima compilacao",
        null=True,
        blank=True,
        help_text="Data/hora da ultima compilacao de skills",
    )
    created_at = models.DateTimeField("Criado em", auto_now_add=True)

    # Hiperparametros de criatividade
    temperature = models.FloatField(
        "Temperature",
        default=0.7,
        help_text="Controla a aleatoriedade (0.0-2.0). Menor = mais deterministico.",
    )
    top_p = models.FloatField(
        "Top P",
        default=1.0,
        help_text="Nucleus sampling (0.0-1.0). Menor = respostas mais focadas.",
    )
    top_k = models.PositiveIntegerField(
        "Top K",
        default=0,
        help_text="Amostragem por top-K (0 = desativado; ex.: 40 = so os 40 tokens mais provaveis).",
    )
    max_tokens = models.PositiveIntegerField(
        "Max Tokens",
        default=4096,
        blank=True,
        help_text="Limite maximo de tokens na resposta.",
    )
    frequency_penalty = models.FloatField(
        "Frequency Penalty",
        default=0.0,
        help_text="Penaliza tokens repetidos (-2.0 a 2.0).",
    )
    presence_penalty = models.FloatField(
        "Presence Penalty",
        default=0.0,
        help_text="Penaliza tokens ja presentes no contexto (-2.0 a 2.0).",
    )
    # ── ReAct + Reflexão ─────────────────────────────────────────────
    modo_reflexivo = models.BooleanField(
        "Auto-avaliação (reflexão)",
        default=False,
        help_text="Ativa auto-avaliação da resposta final antes de encerrar a sessão.",
    )
    max_ciclos_reflexao = models.PositiveIntegerField(
        "Máximo de ciclos de reflexão",
        default=2,
        help_text="Máximo de ciclos de auto-correção por sessão (0 desativa).",
    )

    @property
    def hiperparametros(self) -> dict:
        """Hiperparâmetros de amostragem deste agente para a chamada ao LLM.

        Cada agente tem valores próprios; o runtime os repassa ao provedor
        (formato LangChain ou corpo HTTP do ``RoteadorLLM``). Os valores
        são limitados às faixas aceitas pelos provedores, de modo que um
        POST fora do intervalo nunca derruba a chamada.

        Returns:
            Dict com ``temperature``, ``top_p``, ``top_k``, ``max_tokens``,
            ``frequency_penalty`` e ``presence_penalty``.
        """
        return {
            "temperature": min(max(float(self.temperature or 0.0), 0.0), 2.0),
            "top_p": min(max(float(self.top_p or 0.0), 0.0), 1.0),
            "top_k": max(int(self.top_k or 0), 0),
            "max_tokens": max(int(self.max_tokens or 4096), 1),
            "frequency_penalty": min(max(float(self.frequency_penalty or 0.0), -2.0), 2.0),
            "presence_penalty": min(max(float(self.presence_penalty or 0.0), -2.0), 2.0),
        }

    class Meta:
        verbose_name = "Template de agente"
        verbose_name_plural = "Templates de agente"

    def __str__(self):
        return self.name

    def ativar(self):
        """Ativa o agente (PRONTO/PAUSADO/RASCUNHO/DESATIVADO → ATIVO)."""
        self.life_status = "ATIVO"
        self.is_active = True
        self.save(update_fields=["life_status", "is_active"])

    def pausar(self):
        """Pausa o agente (ATIVO → PAUSADO)."""
        self.life_status = "PAUSADO"
        self.save(update_fields=["life_status"])

    def desativar(self):
        """Desativa o agente (→ DESATIVADO)."""
        self.life_status = "DESATIVADO"
        self.is_active = False
        self.save(update_fields=["life_status", "is_active"])

    def editar(self):
        """Retorna o agente para RASCUNHO a partir de PRONTO (reabre edição).

        Invalida ``spec_json`` (volta para dict vazio) e reseta
        ``compiled_at``, forçando nova compilação e aprovação antes de
        voltar a ATIVO. É uma operação idempotente: se o agente já está
        em RASCUNHO, não altera nada. Agentes em ATIVO/PAUSADO/DESATIVADO
        não são afetados por esta transição.

        Útil quando o supervisor precisa ajustar persona, objetivos,
        tools ou modelo LLM de um agente já aprovado.
        """
        if self.life_status != "PRONTO":
            return
        self.life_status = "RASCUNHO"
        self.spec_json = {}
        self.compiled_at = None
        self.save(update_fields=["life_status", "spec_json", "compiled_at"])

    def diagnostico_prontidao(self):
        """Lista o que falta para o agente poder rodar."""
        faltando = []
        if not (self.persona_prompt or self.role):
            faltando.append("definir persona/cargo (persona_prompt)")
        if not self.objetivos:
            faltando.append("definir objetivos do agente")
        if not self.spec_json:
            faltando.append("compilar o SKILL no designer")
        if not self.model_config_id:
            faltando.append("configurar um modelo LLM")
        if self.compiled_at:
            from skills.models import AgentSkill

            stale = AgentSkill.objects.filter(
                agent_template=self,
                ativa=True,
                skill__updated_at__gt=self.compiled_at,
            ).exists()
            if stale:
                faltando.append("recompilar: skill modificada após última compilação")
        return faltando

    @property
    def pronto_para_rodar(self):
        """True se o agente não tem pendências para executar."""
        return not self.diagnostico_prontidao()


class AgentSession(models.Model):
    """Sessão de execução de um agente com o funcionário."""

    STATUS = (
        ("RUNNING", "Executando"),
        ("WAITING_FOR_APPROVAL", "Aguardando aprovação"),
        ("COMPLETED", "Concluída"),
        ("FAILED", "Falhou"),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    agent_template = models.ForeignKey(
        AgentTemplate, on_delete=models.PROTECT, related_name="sessions", verbose_name="Agente"
    )
    employee = models.ForeignKey(
        Employee,
        on_delete=models.PROTECT,
        related_name="sessions",
        verbose_name="Funcionário",
        null=True,
        blank=True,
        help_text="Pode ficar vazio em sessões de sistema (automação/executor)",
    )
    status = models.CharField("Status", max_length=30, choices=STATUS, default="RUNNING")
    current_turn = models.PositiveIntegerField("Turno atual", default=0)
    max_turns = models.PositiveIntegerField(
        "Teto absoluto de turnos (segurança)",
        default=600,
        help_text="Teto absoluto de segurança contra loop infinito. Não é mais o orçamento por input: o controle por input é o aviso de turnos (limite_aviso_turnos).",
    )
    limite_aviso_turnos = models.PositiveIntegerField(
        "Aviso de turnos por input",
        null=True,
        blank=True,
        help_text="Quantos turnos um único input do usuário pode consumir antes de avisar o humano (não bloqueante). Nulo = sem trava, começa sem limite por input.",
    )
    budget_limit = models.DecimalField(
        "Limite de orçamento", max_digits=12, decimal_places=2, default=10.00
    )
    accumulated_cost = models.DecimalField(
        "Custo acumulado", max_digits=12, decimal_places=6, default=0
    )
    state_data = models.JSONField("Estado do grafo", default=dict, blank=True)
    created_at = models.DateTimeField("Criada em", auto_now_add=True)
    finished_at = models.DateTimeField("Concluída em", null=True, blank=True)
    parent = models.ForeignKey(
        "self",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="sub_sessions",
        verbose_name="Sessão pai",
        help_text="Sessão pai quando esta é uma sub-sessão de workflow",
    )
    requirement_violations = models.PositiveIntegerField(
        "Violações de requisitos",
        default=0,
        help_text="Número de vezes que requisitos foram violados",
    )
    usou_cache = models.BooleanField(
        "Usou cache", default=False, help_text="Se a sessão usou cache de LLM"
    )
    subject = models.CharField(
        "Assunto",
        max_length=200,
        blank=True,
        default="",
        help_text="Assunto da conversa para facilitar identificação",
    )
    aprovacao_expira_em = models.DateTimeField(
        "Expiração da aprovação",
        null=True,
        blank=True,
        help_text="Data/hora em que a decisão de WAITING_FOR_APPROVAL expira (sweeper falha a sessão)",
    )

    class Meta:
        verbose_name = "Sessão de agente"
        verbose_name_plural = "Sessões de agente"
        indexes = [
            models.Index(fields=["employee", "created_at"]),
        ]

    def __str__(self):
        return f"{self.agent_template.name} #{self.id.hex[:8]}"

    def debitar_custo(self, custo):
        """Acumula o custo da chamada na sessão."""
        self.accumulated_cost += custo
        self.save(update_fields=["accumulated_cost"])


class SessionStep(models.Model):
    """Passo individual da sessão para trilha de auditoria."""

    id = models.BigAutoField(primary_key=True)
    session = models.ForeignKey(
        AgentSession, on_delete=models.CASCADE, related_name="steps", verbose_name="Sessão"
    )
    turn = models.PositiveIntegerField("Turno")
    action = models.CharField("Ação", max_length=50)
    tool = models.CharField("Ferramenta", max_length=100, blank=True)
    status = models.CharField("Status", max_length=30, default="done")
    cost = models.DecimalField("Custo do passo", max_digits=12, decimal_places=6, default=0)
    created_at = models.DateTimeField("Criado em", auto_now_add=True)

    class Meta:
        verbose_name = "Passo da sessão"
        verbose_name_plural = "Passos da sessão"
        ordering = ["turn"]

    def __str__(self):
        return f"{self.session_id} / turno {self.turn} / {self.action}"


class AgentTraceEvent(models.Model):
    """Evento de auditoria do grafo (nó, LLM, tool, gate, aprovação, verificação).

    Gravado a cada passo da execução com custo e duração; é a base
    determinística da observabilidade e da medição de custo.
    """

    TIPOS = (
        ("no", "Nó do grafo"),
        ("llm", "Chamada de LLM"),
        ("tool", "Chamada de ferramenta"),
        ("mcp", "Chamada MCP"),
        ("gate", "Gate"),
        ("aprovacao", "Aprovação"),
        ("verificacao", "Verificação"),
    )

    id = models.BigAutoField(primary_key=True)
    session = models.ForeignKey(
        AgentSession, on_delete=models.CASCADE, related_name="trace_events", verbose_name="Sessão"
    )
    turn = models.PositiveIntegerField("Turno")
    tipo = models.CharField("Tipo", max_length=30, choices=TIPOS)
    no = models.CharField("Nó", max_length=100, blank=True)
    detalhe = models.JSONField("Detalhe", default=dict, blank=True)
    custo = models.DecimalField("Custo do evento", max_digits=12, decimal_places=6, default=0)
    duracao_ms = models.IntegerField("Duração (ms)", null=True, blank=True)
    created_at = models.DateTimeField("Criado em", auto_now_add=True)

    class Meta:
        verbose_name = "Evento de rastreio"
        verbose_name_plural = "Eventos de rastreio"
        indexes = [
            models.Index(fields=["session", "turn"]),
            models.Index(fields=["tipo", "created_at"]),
        ]

    def __str__(self):
        return f"{self.session_id} / turno {self.turn} / {self.tipo}"


class CustoRecurso(models.Model):
    """Medição de custo de criação, ativação e execução de agentes.

    Cada evento de recurso (LLM, ferramenta, MCP, API, DuckDB, sandbox,
    armazenamento) é registrado com quantidade, unidade e custo; alimenta
    limites de orçamento e a composição das faturas.
    """

    MOMENTOS = (
        ("criacao", "Criação"),
        ("ativacao", "Ativação"),
        ("execucao", "Execução"),
    )
    RECURSOS = (
        ("llm", "LLM"),
        ("tool", "Ferramenta"),
        ("mcp", "MCP"),
        ("api", "API"),
        ("duckdb", "DuckDB"),
        ("sandbox", "Sandbox"),
        ("storage", "Armazenamento"),
    )

    id = models.BigAutoField(primary_key=True)
    tenant = models.ForeignKey(
        Tenant, on_delete=models.PROTECT, related_name="custos_recurso", verbose_name="Tenant"
    )
    department = models.ForeignKey(
        Department, on_delete=models.SET_NULL, null=True, blank=True, related_name="custos_recurso"
    )
    agent_template = models.ForeignKey(
        AgentTemplate,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="custos_recurso",
    )
    session = models.ForeignKey(
        AgentSession,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="custos_recurso",
    )
    momento = models.CharField("Momento", max_length=30, choices=MOMENTOS)
    recurso = models.CharField("Recurso", max_length=30, choices=RECURSOS)
    provedor = models.CharField("Provedor", max_length=50, blank=True)
    modelo = models.CharField("Modelo", max_length=200, blank=True)
    quantidade = models.DecimalField("Quantidade", max_digits=16, decimal_places=4, default=0)
    unidade = models.CharField("Unidade", max_length=20, blank=True)
    custo = models.DecimalField("Custo (USD)", max_digits=12, decimal_places=6, default=0)
    cache_hit = models.BooleanField(
        "Cache hit", default=False, help_text="Se a resposta veio do cache de LLM"
    )
    tokens_economizados = models.IntegerField(
        "Tokens economizados", default=0, help_text="Número de tokens economizados via cache"
    )
    evento = models.ForeignKey(
        AgentTraceEvent,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="custos",
        verbose_name="Evento de rastreio",
    )
    created_at = models.DateTimeField("Criado em", auto_now_add=True)

    class Meta:
        verbose_name = "Custo de recurso"
        verbose_name_plural = "Custos de recurso"
        indexes = [
            models.Index(fields=["tenant", "created_at"]),
            models.Index(fields=["momento", "recurso"]),
        ]

    def __str__(self):
        return f"{self.momento} / {self.recurso} / {self.custo}"


class Agendamento(models.Model):
    """Tarefa rotineira que dispara uma sessão de sistema do agente.

    O disparo pode ser por temporizador (dias da semana + horário) ou por
    um gatilho de evento (novo e-mail, webhook) ou manual.
    """

    GATILHO_TIPO = (
        ("CRON", "Temporizador (dias e horário)"),
        ("EMAIL", "Novo e-mail recebido"),
        ("WEBHOOK", "Chamada HTTP (webhook)"),
        ("MANUAL", "Apenas manual (executar agora)"),
    )
    DIAS_SEMANA = (
        ("1", "Segunda"),
        ("2", "Terça"),
        ("3", "Quarta"),
        ("4", "Quinta"),
        ("5", "Sexta"),
        ("6", "Sábado"),
        ("7", "Domingo"),
    )
    NOME_DIA = dict(DIAS_SEMANA)

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    agent_template = models.ForeignKey(
        AgentTemplate,
        on_delete=models.CASCADE,
        related_name="agendamentos",
        verbose_name="Agente",
    )
    nome = models.CharField("Nome da tarefa", max_length=200)
    gatilho_tipo = models.CharField(
        "Tipo de gatilho",
        max_length=20,
        choices=GATILHO_TIPO,
        default="CRON",
    )
    dias_semana = models.CharField(
        "Dias da semana",
        max_length=40,
        default="1,2,3,4,5",
        help_text="Dias da semana (1=Segunda a 7=Domingo), separados por vírgula",
    )
    hora = models.IntegerField("Hora", default=9, choices=[(h, f"{h:02d}") for h in range(24)])
    minuto = models.IntegerField("Minuto", default=0, choices=[(m, f"{m:02d}") for m in range(60)])
    gatilho_config = models.JSONField("Configuração do gatilho", default=dict, blank=True)
    prompt = models.TextField("Tarefa (instrução para a sessão)", blank=True)
    is_active = models.BooleanField("Ativo", default=True)
    next_run_at = models.DateTimeField("Próxima execução", null=True, blank=True)
    last_run_at = models.DateTimeField("Última execução", null=True, blank=True)
    tempo_limite_s = models.PositiveIntegerField(
        "Limite de tempo (s)",
        default=300,
        help_text="Tempo máximo de execução da tarefa antes de timeout.",
    )
    max_tentativas = models.PositiveIntegerField(
        "Máximo de tentativas",
        default=3,
        help_text="Tentativas automáticas em caso de falha transitória.",
    )
    tentativa_atual = models.PositiveIntegerField(
        "Tentativa atual", default=0, help_text="Contador de tentativas da execução em curso."
    )
    exclusiva = models.BooleanField(
        "Execução exclusiva",
        default=True,
        help_text="Impede iniciar nova execução se houver uma em andamento para esta tarefa.",
    )
    orcamento_override = models.DecimalField(
        "Orçamento (US$)",
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Orçamento específico desta tarefa (usa o do agente se vazio).",
    )
    aprovacao_automatica = models.BooleanField(
        "Aprovação automática",
        default=False,
        help_text="Em sessões autônomas, aprova ferramentas mutáveis sem intervenção humana.",
    )
    resultado_ultima_execucao = models.TextField(
        "Último resultado",
        blank=True,
        default="",
        help_text="Resultado da última execução bem-sucedida (memória entre corridas).",
    )
    falhas_consecutivas = models.PositiveIntegerField(
        "Falhas consecutivas",
        default=0,
        help_text="Contador de falhas seguidas (retrocede em sucesso).",
    )
    depende_de = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="dependentes",
        verbose_name="Depende de",
        help_text="Só executa após esta tarefa concluir com sucesso.",
    )
    webhook_token = models.CharField(
        "Token do webhook",
        max_length=64,
        blank=True,
        default="",
        help_text="Token opcional para autenticar chamadas ao endpoint de webhook desta tarefa.",
    )
    created_at = models.DateTimeField("Criado em", auto_now_add=True)

    class Meta:
        verbose_name = "Tarefa rotineira"
        verbose_name_plural = "Tarefas rotineiras"
        ordering = ["nome"]

    def __str__(self):
        return f"{self.agent_template.name} / {self.nome}"

    @property
    def crontab_gerado(self):
        """Crontab de 5 campos equivalente ao temporizador (só para CRON)."""
        dias = ",".join(str((int(d) - 1) % 7) for d in self.dias)
        return f"{self.minuto} {self.hora} * * {dias or '*'}"

    @property
    def dias(self):
        """Lista de dias da semana selecionados."""
        return [d.strip() for d in (self.dias_semana or "").split(",") if d.strip()]

    @property
    def dias_semana_display(self):
        """Ex: 'Seg, Ter, Qua, Qui, Sex'."""
        nomes = [self.NOME_DIA.get(d, d) for d in self.dias]
        return ", ".join(nomes[:3]) + "…" if len(nomes) > 3 else ", ".join(nomes) or "—"

    @property
    def horario_display(self):
        return f"{self.hora:02d}:{self.minuto:02d}"

    @property
    def descricao_disparo(self):
        if self.gatilho_tipo == "CRON":
            return f"{self.dias_semana_display} às {self.horario_display}"
        return self.get_gatilho_tipo_display()


class AgendamentoExecucao(models.Model):
    """Histórico de execuções de um agendamento."""

    STATUS = (
        ("PENDING", "Pendente"),
        ("RUNNING", "Executando"),
        ("COMPLETED", "Concluída"),
        ("FAILED", "Falhou"),
    )

    id = models.BigAutoField(primary_key=True)
    agendamento = models.ForeignKey(
        Agendamento, on_delete=models.CASCADE, related_name="execucoes", verbose_name="Agendamento"
    )
    session = models.ForeignKey(
        AgentSession,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="agendamento_execucoes",
        verbose_name="Sessão",
    )
    status = models.CharField("Status", max_length=30, choices=STATUS, default="PENDING")
    resultado = models.TextField("Resultado", blank=True)
    iniciada_em = models.DateTimeField("Iniciada em", auto_now_add=True)
    terminada_em = models.DateTimeField("Terminada em", null=True, blank=True)

    class Meta:
        verbose_name = "Execução de agendamento"
        verbose_name_plural = "Execuções de agendamento"
        ordering = ["-iniciada_em"]

    def __str__(self):
        return f"{self.agendamento.nome} / {self.status}"


class AgentWorkflow(models.Model):
    """Workflow de execução multi-agente.

    Define uma sequência de agentes que trabalham juntos
    em ordem definida, com estado compartilhado.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    nome = models.CharField("Nome", max_length=200)
    descricao = models.TextField("Descrição", blank=True)
    is_active = models.BooleanField("Ativo", default=True)
    created_by = models.ForeignKey(
        Employee,
        on_delete=models.PROTECT,
        related_name="workflows_criados",
        verbose_name="Criado por",
    )
    versao = models.PositiveIntegerField("Versão", default=1)
    created_at = models.DateTimeField("Criado em", auto_now_add=True)
    updated_at = models.DateTimeField("Atualizado em", auto_now=True)
    tenant = models.ForeignKey(
        "multi_tenant.Tenant",
        on_delete=models.CASCADE,
        related_name="workflows",
        verbose_name="Tenant",
    )

    class Meta:
        verbose_name = "Workflow de agente"
        verbose_name_plural = "Workflows de agentes"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.nome} v{self.versao}"


class WorkflowAgent(models.Model):
    """Agente dentro de um workflow.

    Define a ordem, papel e configuração de cada agente
    na sequência de execução do workflow.
    """

    id = models.BigAutoField(primary_key=True)
    workflow = models.ForeignKey(
        AgentWorkflow,
        on_delete=models.CASCADE,
        related_name="agents",
        verbose_name="Workflow",
    )
    template = models.ForeignKey(
        AgentTemplate,
        on_delete=models.CASCADE,
        related_name="workflow_agents",
        verbose_name="Template do agente",
    )
    ordem = models.PositiveIntegerField("Ordem de execução")
    papel = models.CharField(
        "Papel",
        max_length=100,
        help_text="Função do agente (ex: pesquisador, redator, revisor)",
    )
    config = models.JSONField(
        "Configuração",
        default=dict,
        blank=True,
        help_text="Parâmetros específicos deste step",
    )
    created_at = models.DateTimeField("Criado em", auto_now_add=True)
    tenant = models.ForeignKey(
        "multi_tenant.Tenant",
        on_delete=models.CASCADE,
        related_name="workflow_agents",
        verbose_name="Tenant",
    )

    class Meta:
        verbose_name = "Agente do workflow"
        verbose_name_plural = "Agentes do workflow"
        ordering = ["ordem"]

    def __str__(self):
        return f"{self.workflow.nome} / {self.papel} (ordem {self.ordem})"


class SessionArtifact(models.Model):
    """Arquivo gerado por uma tool durante uma sessão, disponível para download."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    session = models.ForeignKey(
        AgentSession,
        on_delete=models.CASCADE,
        related_name="artifacts",
        verbose_name="Sessão",
    )
    tenant = models.ForeignKey(
        Tenant,
        on_delete=models.CASCADE,
        related_name="session_artifacts",
        verbose_name="Tenant",
    )
    employee = models.ForeignKey(
        Employee,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="session_artifacts",
        verbose_name="Funcionário",
    )
    nome_arquivo = models.CharField("Nome do arquivo", max_length=255)
    caminho_absoluto = models.TextField("Caminho absoluto na sandbox")
    mime_type = models.CharField("MIME type", max_length=120, blank=True)
    tamanho_bytes = models.BigIntegerField("Tamanho (bytes)", default=0)
    tool_nome = models.CharField("Tool", max_length=120, blank=True)
    criado_em = models.DateTimeField("Criado em", auto_now_add=True)

    class Meta:
        verbose_name = "Artefato da sessão"
        verbose_name_plural = "Artefatos da sessão"
        ordering = ["-criado_em"]
        indexes = [
            models.Index(fields=["session", "-criado_em"]),
            models.Index(fields=["tenant", "-criado_em"]),
        ]

    def __str__(self):
        return f"{self.nome_arquivo} ({self.session_id})"
