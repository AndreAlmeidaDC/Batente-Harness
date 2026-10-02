# Documento de Requisitos de Produto (PRD): Plataforma Agent Harness Multi-Tenant (Versão 2 - Cobrança & BYOK)

Este documento define a especificação técnica e de engenharia para o desenvolvimento do **Harness Base**, uma infraestrutura genérica, autoconfigurável e multi-tenant construída sobre o framework **Django**. A plataforma destina-se a permitir que pequenas e médias empresas (PMEs) criem departamentos e que funcionários não técnicos modelem e configurem seus próprios agentes de IA (funcionários digitais) integrados às suas ferramentas cotidianas, de maneira segura, determinística e controlável.

A versão 2 desta especificação introduz um motor de faturamento recorrente (*SaaS Billing Tiers*) integrado a um sistema de roteamento dinâmico de chaves de API, permitindo que as PMEs tragam seus próprios provedores de LLM (*Bring Your Own Key - BYOK*) com base nas permissões de seu plano de assinatura.

---

## 1. Visão Geral do Produto e Princípios de Design

### 1.1 O Paradigma: Agente = Modelo + Harness
Modelos de linguagem (LLMs) são excelentes para raciocinar e tomar decisões de forma probabilística, mas falham em executar tarefas operacionais complexas e duráveis de forma autônoma sem supervisão determinística [607, 608]. O **Harness** funciona como o andaime (*scaffolding*) clássico de engenharia de software ao redor do modelo [576, 608, 620]. Enquanto o modelo produz a *intenção*, o harness a traduz em *ação controlada, verificável e auditável* no mundo real [569].

### 1.2 Princípios de Engenharia
*   **Código Impõe, Prompt Sugere:** Regras de segurança críticas (como controle de permissões e escrita em arquivos) nunca devem ser delegadas ao prompt do sistema, pois este é probabilístico e vulnerável a jailbreaks e injeções de prompt [578, 585, 360]. O harness impõe restrições em código estrito e determinístico [578, 360].
*   **Alta Coesão e Baixo Acoplamento:** A arquitetura do Django será dividida em aplicações independentes e especializadas. Cada componente do Harness atua como uma camada isolada de controle [571, 572, 578].
*   **Zero-Trust Sandbox:** Toda computação e execução de código/scripts gerados pelos agentes devem rodar em ambientes isolados e descartáveis (microVMs ou containers), totalmente desacoplados do servidor de controle do Django [10, 350, 585].
*   **FinOps & Roteamento Dinâmico:** O harness implementa limites rígidos de iteração, orçamentos financeiros configuráveis e capacidade de rotear chamadas de LLM tanto para a infraestrutura central do SaaS quanto para os provedores privados das empresas (BYOK), dependendo do plano de assinatura [410, 415, 149].

---

## 2. Modelagem do Banco de Dados & Estrutura Multi-Tenant

Para sustentar a autoconfiguração por parte do cliente, a precificação SaaS por planos e a flexibilidade de provedores de LLM, o banco de dados do Django (PostgreSQL) deve isolar logicamente os workspaces das empresas, organizando o acesso em uma estrutura de planos de contratação, faturamento e BYOK.

```
+-------------------------------------------------------------+
|                      BILLING PLAN (Plano)                   |
|  - Define preços, cotas de agentes, departamentos e BYOK     |
+------------------------------+------------------------------+
                               |
                               v
+-------------------------------------------------------------+
|                        TENANT (Empresa)                      |
|  - Vinculado a um plano. Configura chaves BYOK se permitido |
+------------------------------+------------------------------+
                               |
                               v
+-------------------------------------------------------------+
|                     DEPARTMENT (Departamento)                |
|  - Workspace lógico, memórias compartilhadas, permissões     |
+------------------------------+------------------------------+
                               |
                               v
+-------------------------------------------------------------+
|                      EMPLOYEE (Funcionário)                  |
|  - Identidade humana de controle e auditoria                |
+------------------------------+------------------------------+
                               |
                               v
+-------------------------------------------------------------+
|                        AGENT (Agente)                       |
|  - Cognição, template de prompts, skills e tools ativas     |
+-------------------------------------------------------------+
```

### 2.1 Especificação de Planos de Cobrança e BYOK
A plataforma gerencia o acesso a recursos críticos (como o número máximo de departamentos, cotas de agentes ativos e conexão de servidores MCP) por meio de um modelo de dados de Planos. Além disso, o recurso de **Bring Your Own Key (BYOK)** permite que empresas do tier *Enterprise/Pro* configurem suas próprias credenciais de LLM para evitar repasses de margem de tokens, garantindo soberania de dados.

### 2.2 Especificação de Models Django (`harness_multi_tenant`)

```python
from django.db import models
from django.contrib.auth.models import User
import uuid


class BillingPlan(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(
        max_length=100, verbose_name="Nome do Plano"
    )  # ex: Basic, Pro, Enterprise
    price_monthly = models.DecimalField(
        max_digits=10, decimal_places=2, verbose_name="Preço Mensal (BRL)"
    )
    max_departments = models.IntegerField(default=3, verbose_name="Máximo de Departamentos")
    max_agents_per_dept = models.IntegerField(
        default=5, verbose_name="Máximo de Agentes por Departamento"
    )
    max_monthly_tokens = models.BigIntegerField(
        default=1000000, verbose_name="Limite Mensal de Tokens (Plataforma)"
    )
    allow_custom_llm_provider = models.BooleanField(
        default=False, verbose_name="Permitir Provedor LLM Próprio (BYOK)"
    )
    allow_external_mcp = models.BooleanField(
        default=True, verbose_name="Permitir Conexão de Servidores MCP Externos"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} - R$ {self.price_monthly}/mês"


class Tenant(models.Model):
    PLAN_STATUS_CHOICES = (
        ("ACTIVE", "Ativo"),
        ("PAST_DUE", "Aguardando Pagamento"),
        ("SUSPENDED", "Suspenso"),
        ("CANCELED", "Cancelado"),
    )

    PROVIDER_CHOICES = (
        ("OPENAI", "OpenAI"),
        ("ANTHROPIC", "Anthropic"),
        ("DEEPSEEK", "DeepSeek"),
        ("AZURE", "Azure OpenAI Proxy"),
        ("OLLAMA", "Ollama (Local/VPN)"),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255, verbose_name="Nome da Empresa")
    active_plan = models.ForeignKey(BillingPlan, on_delete=models.PROTECT, related_name="tenants")
    plan_status = models.CharField(max_length=30, choices=PLAN_STATUS_CHOICES, default="ACTIVE")

    # Roteamento de Chaves e Provedores (BYOK)
    byok_enabled = models.BooleanField(default=False, verbose_name="Habilitar Chave Própria (BYOK)")
    byok_provider = models.CharField(
        max_length=50,
        choices=PROVIDER_CHOICES,
        blank=True,
        null=True,
        verbose_name="Provedor de LLM Privado",
    )
    byok_model_name = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name="Nome do Modelo Alvo (ex: deepseek-coder)",
    )
    byok_api_key_vault_ref = models.CharField(
        max_length=255,
        blank=True,
        null=True,
        help_text="Referência externa segura no Vault para a chave da PME",
    )
    byok_api_base_url = models.URLField(
        blank=True,
        null=True,
        help_text="Endpoint customizado se aplicável (ex: Azure, VPC própria)",
    )

    # Chaves da Plataforma (Usadas se BYOK estiver desativado)
    platform_api_key_vault_ref = models.CharField(
        max_length=255,
        blank=True,
        null=True,
        help_text="Referência para chaves administradas pelo SaaS",
    )

    # Limites e Consumo Financeiro (FinOps)
    max_monthly_budget = models.DecimalField(
        max_digits=10, decimal_places=2, default=50.00, verbose_name="Orçamento Limite Mensal (USD)"
    )
    current_monthly_spend = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0.00,
        verbose_name="Gasto de Tokens Consumidos (USD)",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class Invoice(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="invoices")
    billing_period_start = models.DateField(verbose_name="Início do Período")
    billing_period_end = models.DateField(verbose_name="Fim do Período")
    base_amount = models.DecimalField(
        max_digits=10, decimal_places=2, verbose_name="Valor Base do Plano (BRL)"
    )
    usage_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0.00,
        help_text="Consumo excedente de tokens (caso use chaves da plataforma)",
    )
    total_amount = models.DecimalField(
        max_digits=10, decimal_places=2, verbose_name="Valor Total Faturado"
    )
    is_paid = models.BooleanField(default=False, verbose_name="Fatura Paga?")
    paid_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Fatura {self.tenant.name} - {self.billing_period_end}"


class Department(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="departments")
    name = models.CharField(max_length=100, verbose_name="Nome do Departamento")
    description = models.TextField(blank=True)

    class Meta:
        unique_together = ("tenant", "name")

    def __str__(self):
        return f"{self.tenant.name} - {self.name}"


class Employee(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    department = models.ForeignKey(Department, on_delete=models.CASCADE, related_name="employees")
    is_department_admin = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.user.username} ({self.department.name})"


class AgentTemplate(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    department = models.ForeignKey(Department, on_delete=models.CASCADE, related_name="agents")
    name = models.CharField(max_length=100, verbose_name="Nome do Cargo/Agente")
    persona_prompt = models.TextField(help_text="Prompt de Identidade/Sistema estável")
    skill_markdown_file = models.FileField(
        upload_to="skills/", blank=True, help_text="Procedimento Operacional Padrão (SKILL.md)"
    )
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(Employee, on_delete=models.SET_NULL, null=True)

    def __str__(self):
        return f"{self.name} - {self.department.name}"
```

---

## 3. Arquitetura dos Apps Django (O Core do Harness)

A modularidade do sistema será garantida por meio da divisão das capacidades do andaime em aplicativos altamente especializados, detalhados a seguir.

### 3.1 App: `django_app_agent` (Loop e Orquestração Cognitiva)
*   **Responsabilidade:** Implementar o loop básico de turno cognitivo (*Perceber -> Planejar -> Agir -> Observar*) [524, 526], orquestrando grafos de estado duráveis via LangGraph/LangChain sem acoplar a infraestrutura operacional [576, 577].
*   **Roteamento Dinâmico de LLM baseada em Assinatura:**
    No início de cada `AgentSession`, o runner do Django consulta as configurações de `Tenant` e `BillingPlan` correspondentes.
    - Se o inquilino contratou um plano que permite **BYOK** (`allow_custom_llm_provider = True`) e configurou chaves customizadas (`byok_enabled = True`), o sistema instancia o conector do provedor customizado, enviando as chamadas de rede diretamente para a API do cliente (OpenAI, Anthropic, DeepSeek ou Ollama local) [149].
    - Se a empresa usa as chaves da plataforma, as transações são cobradas por cota. O custo é calculado via metadados de tokens de resposta (`track_costs`) e debitado de seu saldo [390, 391].
*   **Componentes de Engenharia:**
    *   **Anti-Runaway Engine:** Interceptor de turnos que monitora a contagem de passos e impede laços repetitivos infinitos (ex: o modelo tentando ler e falhando no mesmo arquivo várias vezes) [647].
    *   **State Machine Runner:** Gerenciador assíncrono (via Celery) que executa os passos do agente e os persiste sequencialmente [407].
*   **Models:**
    ```python
    class AgentSession(models.Model):
        STATUS_CHOICES = (
            ("RUNNING", "Em Execução"),
            ("WAITING_FOR_APPROVAL", "Aguardando Aprovação Humana"),
            ("COMPLETED", "Concluído"),
            ("FAILED", "Falhou"),
        )
        id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
        agent_template = models.ForeignKey(AgentTemplate, on_delete=models.CASCADE)
        employee = models.ForeignKey(
            Employee, on_delete=models.CASCADE, help_text="Usuário que iniciou a sessão"
        )
        status = models.CharField(max_length=30, choices=STATUS_CHOICES, default="RUNNING")
        current_turn = models.IntegerField(default=0)
        max_turns = models.IntegerField(default=15)

        # Limites dinâmicos herdados do roteador de planos
        budget_limit = models.DecimalField(
            max_digits=6,
            decimal_places=4,
            default=2.0000,
            help_text="Orçamento máximo em USD por sessão",
        )
        accumulated_cost = models.DecimalField(max_digits=6, decimal_places=4, default=0.0000)

        state_data = models.JSONField(
            default=dict, help_text="O estado completo persistido do grafo do agente"
        )
        created_at = models.DateTimeField(auto_now_add=True)
    ```

### 3.2 App: `harness_context` (Context Pipeline & Caching)
*   **Responsabilidade:** Montar dinamicamente a janela de contexto enviada ao modelo, ordenando o conteúdo por volatilidade para garantir o acerto do cache do provedor (Prompt Caching) e prevenir o enfraquecimento cognitivo da janela longa (*Context Rot*) [579, 660, 661].
*   **Ajuste Dinâmico para Provedores Customizados:**
    O pipeline de contexto precisa se ajustar conforme as capacidades do provedor selecionado (especialmente se o Tenant utilizar BYOK) [162]. Por exemplo, se o modelo configurado for da família Claude, o contexto é empacotado em blocos XML com tags delimitadoras; se for DeepSeek ou OpenAI, o contexto é serializado no formato JSON nativo de mensagens [85].
*   **Níveis de Volatilidade do Pipeline (De estável a volátil):**
    1.  *Identidade de Sistema:* Prompt estável do modelo (alta cacheabilidade) [663].
    2.  *Instruções Estáveis (SOPs):* O arquivo `SKILL.md` carregado dinamicamente [663].
    3.  *Ambiente e Regras do Projeto:* Carregamento do arquivo `AGENTS.md` e metadados de workspace [661, 663].
    4.  *Memórias Semânticas:* Trechos recuperados dinamicamente via Agentic RAG [663].
    5.  *Janela Volátil:* Histórico recente de mensagens e retornos de ferramentas (limpo ou resumido ciclicamente) [663].
*   **Mecanismo de Compactação (`harness_context.compactor`):**
    *   Implementação de uma "escada de agressividade" automática [678, 682]:
        1.  *Truncar:* Limitar outputs de terminal muito longos na origem, mantendo o cabeçalho e o rodapé [680, 682].
        2.  *Poda (Pruning):* Descartar ou ocultar do modelo os payloads brutos de ferramentas antigas, preservando apenas as assinaturas de chamadas [683].
        3.  *Sumarização:* Acionar um modelo mais econômico (ex: Claude Haiku ou Gemini Flash) para gerar uma síntese do histórico mantendo intactos os planos pendentes e o estado final dos arquivos [683].

### 3.3 App: `harness_tools` (Tool Registry & Protocolos MCP)
*   **Responsabilidade:** Gerenciar o barramento universal de capacidades dos agentes [578]. Ele expõe ferramentas locais (*Built-in Library*) e se conecta a servidores externos baseados no protocolo unificado **Model Context Protocol (MCP)** [191, 192, 193].
*   **Gating de Ferramentas Baseada em Plano:**
    Se o plano contratado restringir o uso de ferramentas ou servidores MCP externos (`allow_external_mcp = False`), o registro bloqueia preventivamente o mapeamento desses servidores para as sessões do inquilino, prevenindo o *abuse* de runtime.
*   **Biblioteca de Ferramentas Pré-definidas (Out-of-the-box):**
    *   `FileSkill` (Office): Leitura e manipulação segura de arquivos Excel, Word e PDFs corporativos usando Pydantic para estruturar outputs e isolamento seguro de sandbox [104, 324].
    *   `WebSkill` (Navegação): Mecanismos de scraping simples e consultas semânticas à web sem expor chaves de API [107].
    *   `CommSkill` (Email/Teams): Integração de leitura e geração de rascunhos de e-mails, delegando o envio final à confirmação [131, 503].
*   **Models:**
    ```python
    class McpServerConnector(models.Model):
        department = models.ForeignKey(Department, on_delete=models.CASCADE, related_name=\"mcp_servers\")
        name = models.CharField(max_length=100, help_text="Nome identificador do servidor MCP")
        transport_type = models.CharField(max_length=20, choices=(('STDIO', 'Stdio (Local)'), ('SSE', 'SSE / HTTP (Remoto)')), default='STDIO')
        command = models.CharField(max_length=255, blank=True, help_text="Comando de inicialização ex: npx, uvx")
        args = models.JSONField(default=list, blank=True, help_text="Argumentos passados ao comando")
        endpoint_url = models.URLField(blank=True, help_text="URL do servidor MCP para transporte remoto")
        is_active = models.BooleanField(default=True)
    ```

### 3.4 App: `harness_permissions` (Execution Boundary e Segurança)
*   **Responsabilidade:** Atuar como o interceptador físico imutável de todas as ações mutáveis propostas pelo agente antes de sua execução real [578, 584].
*   **Princípio Base: Zero Trust em Código** [330].
    *   **Allowlist sobre Blocklist:** Comandos permitidos no terminal de sandbox são mapeados rigorosamente (ex: apenas `pytest`, `ruff check`, `git`). Todo o restante é terminantemente bloqueado [586].
    *   **Validação Estrita de Caminho:** Prevenir ataques de *Path Traversal* resolvendo caminhos absolutos e comparando-os com o diretório de workspace permitido para o Tenant [349, 585].
*   **Pseudocódigo de Validação de Sandbox:**
    ```python
    from pathlib import Path


    def validate_execution_boundary(proposed_path: str, tenant_workspace_dir: str):
        # Resolve caminhos absolutos e impede truques de string como "../"
        resolved_workspace = Path(tenant_workspace_dir).resolve()
        resolved_target = Path(proposed_path).resolve()

        # O código impõe: Se o arquivo alvo não herdar do workspace do tenant, aborta fisicamente
        if not resolved_target.is_relative_to(resolved_workspace):
            raise PermissionError(
                f"Security Violation: Path {proposed_path} escapes workspace boundary."
            )
    ```

### 3.5 App: `harness_memory` (Memória e Agentic RAG)
*   **Responsabilidade:** Fornecer armazenamento durável de trajetórias e dados contextuais da empresa sem sobrecarregar a memória de curto prazo do agente [51, 296, 578].
*   **Models e Estrutura de Camadas:**
    ```python
    class EpisodicMemory(models.Model):
        employee = models.ForeignKey(Employee, on_delete=models.CASCADE)
        key = models.CharField(max_length=100)
        value = models.JSONField(
            help_text="Preferências persistentes extraídas do comportamento do funcionário"
        )
        updated_at = models.DateTimeField(auto_now=True)


    class SemanticDocumentChunk(models.Model):
        department = models.ForeignKey(Department, on_delete=models.CASCADE)
        document_name = models.CharField(max_length=255)
        content = models.TextField(help_text="Pedaço de conhecimento indexado (políticas, preços, etc)")
        vector_embedding = models.JSONField(
            null=True, blank=True, help_text="Vetor armazenado se não houver DB vetorial externo"
        )
    ```
*   **Agentic RAG Engine:** O próprio agente invoca a ferramenta de busca interna (`query_knowledge_base`) no loop do LangGraph apenas quando necessário, formulando e refinando chaves de pesquisa semanticamente de forma ativa [310, 311].

### 3.6 App: `harness_verification` (Loops de Verificação)
*   **Responsabilidade:** Implementar a lógica determinística de pós-processamento de ações e avaliação de entrega (*\"O gerador propõe, o verificador dispõe\"*) [38, 353, 591].
*   **Garantia de Qualidade em Runtime:**
    *   Se o agente gerar ou modificar uma planilha Office ou código no workspace do inquilino, o app de verificação aciona imediatamente linters e validadores de integridade (ex: garantindo que planilhas geradas não contenham erros de fórmula ou corrupções de formatação antes de encerrar o turno) [353, 591].
    *   O feedback técnico de falha é injetado como um novo turno de sistema para o modelo tentar se autocorrigir em sandbox de forma contínua [353, 592].

---

## 4. Componentes de Integração e Interface do Usuário (No-Code UX)

Para garantir que funcionários não técnicos possam operar o sistema com segurança, a interface web do Django encapsulará os componentes complexos sob fluxo visuais simples.

```
                         WORKFLOW DE APROVAÇÃO ASÍNCRONO
                        
[Agente em Execução] ---> [Ação Mutável Solicitada] ---> [Permissão Crítica?] 
                                                                |
                                                      (Sim)     v
                                                  [Alterar status para:
                                                   WAITING_FOR_APPROVAL]
                                                                |
                                                                v
                                                  [Notificar Funcionário]
                                                                |
                                                                v
                                                  [Painel Interativo Web]
                                                  [Aprovar / Editar / Rejeitar]
                                                                |
                                                      (Aprovado)v
[Retomar Execução] <--------------------------------------------+
```

### 4.1 Habilidades Declarativas No-Code (`SKILL.md`)
Os usuários desenham fluxos na interface que o Django compila em arquivos de especificação `SKILL.md` (no formato padrão *agentskills.io*) [208]. Os agentes lêem as seções e as aplicam de forma determinística [208]:
1.  **Clarification Gates:** Perguntas estruturadas que o agente deve responder para o usuário antes de iniciar o trabalho (ex: \"Verifique o ID da nota fiscal\") [211].
2.  **Rationalizations:** Regras e restrições que barram atalhos perigosos (ex: \"Nunca envie o relatório ao cliente antes de validar as margens\") [211].
3.  **Verification Checklists:** Provas concretas exigidas pelo harness para dar a tarefa como entregue [211].

### 4.2 Inbox de Aprovação Humana (Human-in-the-Loop)
Quando uma ação de alto risco (ex: enviar email externo, salvar arquivo final, rodar script) é disparada por um agente, o app `harness_permissions` congela o loop da thread assíncrona do Celery e envia o estado da sessão para a fila de aprovações.

*   **Interface Web (Simplificada):** O funcionário de seu respectivo departamento enxerga um painel limpo estilo "Inbox" contendo cards de solicitação de permissão pendentes.
*   **Ações do Painel:**
    *   *Aprovar:* Descongela o loop do agente enviando um retorno `SUCCESS` [149].
    *   *Editar:* Permite ao usuário editar fisicamente a resposta antes que o agente prossiga (ex: alterar o corpo do e-mail proposto) [149].
    *   *Rejeitar:* Cancela o passo e fornece feedback descritivo em linguagem natural para o robô recalibrar e tentar uma abordagem alternativa [149].

### 4.3 Sandbox Manager (Isolamento Físico de Execução)
*   **Computação Isolada:** Cada run/sessão do agente adquire uma sandbox descartável. O Django se comunica com o runner por requisições de rede isoladas em barramentos PTY/gRPC.
*   **Provedores Suportados (Configuráveis por Tenant):**
    *   *E2B / Daytona (Produção):* MicroVMs efêmeras que provisionam ambiente linux estéril, executam ferramentas do Office e scripts do agente com tempo limite de 30s e são autodestruídas [9, 121, 351, 585].
    *   *Docker (Desenvolvimento Local):* Containers Docker rodando em namespaces isolados de rede sem acesso direto ao host [350, 585].

### 4.4 Portal de Faturamento e Roteamento BYOK (Novidade V2)
A plataforma Django expõe uma seção administrativa de faturamento (*Billing Hub*) para o administrador da PME [394]:
*   **Gestão de Plano:** O administrador pode assinar ou migrar de plano (ex: Basic para Pro). As cotas de departamentos, agentes e o acesso à flag de ativação do BYOK são ajustados em tempo real no Django de acordo com o plano [394].
*   **Painel BYOK:** Caso o plano permita chaves próprias, uma tela simplificada exibe o formulário de conexão segura para o provedor de LLM [393]:
    - Campo dropdown para selecionar o provedor (ex: Anthropic, DeepSeek).
    - Campo para informar o modelo preferido.
    - Campo de injeção da API Key (criptografada e salva no Vault, com referência mapeada no banco) [10].
    - Campo de URL de Endpoint (para redes privadas ou servidores locais Ollama).
*   **Controle de Cotas em Tela:** Se o cliente usar chaves da plataforma, um medidor visual mostra em tempo real a quantidade de tokens consumida no período em relação ao limite total do plano [390].

### 4.5 Chat com Agentes (Interface de Conversa)

O chat é o ponto principal de interação entre o funcionário e os agentes de IA.

**Componentes:**

*   **Sidebar de Conversas:** Lista sessões recentes com ID truncado (`[:8]`), assunto e status colorido.
*   **Campo de Assunto:** Campo opcional para identificar o tema da conversa, exibido na sidebar para facilitar localização com múltiplas sessões.
*   **Área de Mensagens:** Renderização markdown completa (tabelas, listas, código, blockquotes, bold, italic) usando biblioteca `marked.js`.
*   **Input Sempre Visível:** Habilitado quando sessão ativa, desabilitado (com aviso visual) quando agente processando.
*   **Polling Inteligente:** Verifica status a cada 3 segundos com limite de 200 tentativas (~10 minutos).
*   **Atalhos:** Enter para enviar, Shift+Enter para nova linha.
*   **Anexos:** Upload de arquivos com preview antes do envio (PDF, DOCX, XLSX, CSV, imagens).

**Modelo Estendido (`AgentSession`):**

```python
class AgentSession(models.Model):
    # ... campos existentes
    subject = models.CharField(
        "Assunto",
        max_length=200,
        blank=True,
        default="",
        help_text="Assunto da conversa para facilitar identificação",
    )
```

**Fluxo de Status do Chat:**

```
RUNNING           → Input desabilitado + indicador de processamento animado
WAITING_FOR_APPROVAL → Alerta amarelo + link para Inbox de aprovação
COMPLETED         → Link para relatório final + botão limpar sessão
FAILED            → Mensagem de erro + opção de nova tentativa
```

### 4.6 Dashboard Executivo (Métricas Macro)

O dashboard principal exibe métricas de negócio em tempo real para o funcionário.

**KPIs Implementados:**

| KPI | Fonte de Dados | Atualização |
|-----|----------------|-------------|
| Sessões Ativas | `AgentSession` | Tempo real |
| Agentes Ativos/Total | `AgentTemplate` | Estático |
| Custo do Mês (R$) | `CustoRecurso` | Diário |
| Tokens Consumidos | `CustoRecurso` | Diário |
| Taxa de Conclusão (%) | `AgentSession` | Calculado |
| Aprovações Pendentes | `ExecutionRequest` | Tempo real |

**Gráfico de Tokens por Modelo (Últimos 7 Dias):**

*   Barras verticais empilhadas por provedor de LLM.
*   Cores dinâmicas por provedor: OpenAI (verde), Anthropic (roxo), Google (amarelo), DeepSeek (ciano), outros (cinza).
*   Legenda automática baseada em `TenantModelConfig` configurado.
*   Tooltip com detalhes por dia e provedor.

**Atividades Recentes:**

*   Últimas 10 atividades (passos de sessão + pedidos de aprovação).
*   Status colorido: RUNNING (verde), COMPLETED (verde), FAILED (vermelho), PENDING (amarelo).
*   Link rápido para Inbox quando há aprovações pendentes.

### 4.7 Governança e Níveis de Permissão

A governança controla o que os agentes podem fazer sem aprovação humana.

**Componentes:**

*   **Painel de Governança:** Visão geral com KPIs (departamentos, usuários, níveis, agentes, sessões) e caixa explicativa sobre como funciona.
*   **Níveis de Governança:** Cards visuais com badges de permissões ativas (verde) e descrição de cada permissão.
*   **Formulário de Nível:** Explicação contextual de cada permissão com descrição de impacto.

**Permissões Disponíveis:**

| Permissão | Descrição | Nível de Impacto |
|-----------|-----------|------------------|
| Criar agentes | Criação e configuração no designer | Alto |
| Gerenciar departamentos | CRUD departamentos e presets | Alto |
| Gerenciar usuários | CRUD funcionários e papéis | Alto |
| Executar rotinas | Tarefas agendadas e temporizadas | Médio |
| Ver auditoria | Acesso a traces e custos | Baixo |
| Gerenciar billing | Configuração LLM/BYOK/planos | Crítico |

**Fluxo de Aplicação:**

```
1. Admin cria Nível de Governança (define permissões)
2. Admin atribui Nível ao Departamento (na tela de departamento)
3. Agentes do departamento herdam permissões do nível
4. Ações sem permissão → sessão entra em WAITING_FOR_APPROVAL
5. Supervisor aprova/rejeita via Inbox
```

### 4.8 Conectores MCP (Plugins)

A página de plugins gerencia servidores MCP externos integrados aos agentes.

**Melhorias de UX:**

*   Campo de pesquisa proporcional (max-w-2xl, padding reduzido).
*   Cards com hover e animação de elevação.
*   Badges de status (Ativo/Inativo) com cores semânticas.
*   Paginação inteligente com navegação por página.
*   Filtro por categoria com presets populares.

---

## 5. Matriz de Risco e Mitigações de Segurança de IA

| Ameaça de IA / SaaS | Vetor de Ataque | Mitigação do Harness Base (Django) |
| :--- | :--- | :--- |
| **Indirect Prompt Injection** | O agente lê um e-mail ou navega em um site de fornecedor que contém instruções ocultas maliciosas [339]. | **Egress Filtering:** A sandbox é proibida fisicamente de realizar conexões outbound de rede, exceto para domínios listados de forma estrita em proxy de borda [10]. |
| **Exfiltração de Credenciais** | Modelo é convencido a enviar chaves de API secretas das ferramentas integradas para servidores maliciosos [10]. | **Secrets Isolation:** As chaves de API das ferramentas das PMEs (Vault) nunca residem no contexto ou no filesystem do sandbox. Elas permanecem no host do Django e são injetadas apenas na camada de transporte HTTP [10]. |
| **Vazamento de Chaves BYOK** | Uma injeção de prompt faz o agente revelar a API key que o Tenant configurou de forma privada [10]. | **Vault References:** A API Key do Tenant nunca é carregada ou lida pelas threads do agente no Sandbox. O motor do Django faz a requisição de roteamento utilizando a referência do Vault no servidor de controle seguro [10]. |
| **Bypass de Limites por Inadimplência** | Um Tenant suspenso tenta continuar acionando agentes burlando o backend de faturamento [391]. | **Tenant Gatekeeper Middleware:** Toda ativação de Celery Task ou chamada ao loop do LangGraph executa um check de status de plano (`plan_status == 'ACTIVE'`). Se houver inadimplência, a sessão é abortada no nível do ORM do Django [391]. |
| **Loop Runaway (Loop Infinito)** | O agente entra em um ciclo custoso de requisições de modelo gerando despesa de tokens imprevista [410]. | **FinOps Budget Watchdog:** Validação determinística a cada chamada. Caso o custo acumulado ultrapasse o teto configurado por departamento, o harness força o encerramento do loop e alerta o usuário [410, 415]. |
| **Ações Destrutivas por Engano** | Modelo propõe a exclusão ou mutação de dados críticos da empresa por erro semântico de raciocínio [315]. | **Permission Gates:** Todo endpoint mutável ou destrutivo exige obrigatoriamente validação via Inbox de Aprovação Humana, tornando impossível mutações sem assinatura do usuário [584, 587]. |
| **Ataques de Path Traversal** | O modelo tenta ler segredos de configuração como `/workspace/../../.env` [343, 349]. | **Path Resolution Wrapper:** Resolução absoluta usando bibliotecas determinísticas de software que bloqueiam no host qualquer acesso fora da pasta do Tenant [349, 585]. |
