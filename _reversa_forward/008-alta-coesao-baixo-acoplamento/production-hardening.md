# Plano de Hardening e Produção Multi-Tenant

> **Feature base:** `008-alta-coesao-baixo-acoplamento`
> **Data:** 2026-09-23
> **Status:** proposta para aprovação
> **Escopo:** plataforma interna multi-tenant para PMEs, com isolamento entre matriz e filiais
> **Regra de execução:** uma ação por vez; cada ação só avança após teste e aprovação do responsável

## 1. Objetivo

Transformar o Harness Base PME em uma plataforma multi-tenant pronta para operação controlada por empresas de pequeno e médio porte, com isolamento de dados entre:

- PMEs independentes;
- matriz e filiais de uma mesma PME;
- departamentos e unidades operacionais;
- usuários, agentes, ferramentas, documentos, sessões, auditorias e custos.

O produto **não será SaaS**. Não haverá cadastro público, onboarding automático, cobrança pública ou isolamento entre clientes como objetivo comercial. O modelo será de instalação/operação por PME ou por grupo empresarial, com administração interna e provisionamento controlado.

Este documento incorpora as pendências existentes da feature 008 e os bloqueadores de produção identificados na análise do projeto.

## 2. Decisões de escopo

### 2.1 Hierarquia de isolamento

A hierarquia canônica será:

```text
Tenant/PME
  └── Department/Unidade (matriz, filial ou departamento)
        └── Employee
              └── AgentTemplate
                    └── AgentSession
```

A decisão inicial é usar `Tenant` para a PME e `Department` para matriz, filial ou departamento operacional. A separação entre matriz e filial será feita pelo `department_id` e pelas permissões do `Employee`.

A hierarquia não poderá ser inferida somente pelo nome do departamento. Toda consulta operacional deverá carregar o tenant e a unidade da requisição.

### 2.2 Papéis

| Papel | Escopo |
|---|---|
| Administrador da PME | Todos os departamentos da empresa |
| Administrador da matriz | Departamentos subordinados à matriz |
| Supervisor de filial | Department do próprio usuário |
| Funcionário | Department do próprio usuário |
| Auditor | Apenas leitura, conforme nível de governança |

### 2.3 Limites de produto

- Não expor cadastro público nem onboarding self-service.
- Não permitir que um usuário autenticado selecione tenant, department, agent ou recurso sem validação de escopo.
- Não permitir que uma filial leia, escreva, indexe ou execute ação em nome de outra filial.
- Não tratar `current_tenant` enviado pelo cliente como fonte de autorização.
- Não usar apenas o UUID do objeto como autorização; toda operação deve validar tenant, department, owner e papel.

## 3. Situação atual e veredito

O fluxo feliz do chat simples possui implementação de interface, sessão, tarefa Celery, `RuntimeReact`, LLM e persistência. Porém, a análise encontrou bloqueadores que impedem declarar o sistema pronto para produção:

- aprovação humana não fecha a retomada da sessão;
- há autorização incompleta entre tenants, matriz e filiais;
- ferramentas REST, MCP e plugins escapam do catálogo de governança;
- RAG depende de configuração inconsistente e pode falhar silenciosamente;
- custo, trace de LLM e passos de auditoria não são persistidos pelo runtime padrão;
- o build Docker não declara o servidor web usado pelo comando de inicialização;
- não existe healthcheck válido, serviço de migrations ou worker de agendamentos no Compose;
- Vault de produção não está implementado;
- a suíte de testes não possui evidência atual de aprovação ponta a ponta.

**Veredito:** o sistema está em fase de hardening pré-produção. Nenhuma ação deste documento deve ser considerada concluída apenas porque a implementação existe; ela precisa passar pelo portão de teste e aprovação definido aqui.

### 3.1 Matriz de escopo por endpoint (T101)

Legenda de escopo: **T** = filtra `tenant` · **D** = filtra `department` (do usuário ou explícito) · **E** = ownership por `employee` · **S** = `scoped_templates`/`scoped_skills` · **—** = sem filtro de escopo · **G** = catálogo global de sistema (presets/biblioteca, sem tenant por design) · **SU** = `is_superuser` (plataforma).

Achado: **OK** = escopo adequado · **IDOR** = pk sem escopo (cross-tenant) · **VAZ** = listagem vazamento · **LIG** = vínculo (m2m/FK) aceita id sem validar tenant · **PERM** = escopo OK mas permissão insuficiente.

| App / view | Rota (exemplo) | Escopo | Achado |
|---|---|---|---|
| interface_no_code.chat `chat_agente` GET | `/chat/<sid>/` | T+E (lista própria; `active` só da lista) | OK |
| interface_no_code.chat `chat_agente` POST | `/chat/<sid>/` | T+E (`_sessao_do_usuario`) | OK (T110) |
| interface_no_code.chat `nova_sessao` | `/chat/nova/` | S+T | OK |
| interface_no_code.chat `retry/encerrar/ajax` | `/chat/<sid>/*` | T+E (`_sessao_do_usuario`) | OK (T111) |
| interface_no_code.sessao `relatorio_sessao` | `/sessao/<sid>/` | T+E / T (sistema via template) | OK (T111) |
| interface_no_code.inbox `inbox_aprovacao` | `/inbox/` | T+D+E | OK |
| interface_no_code.inbox `decidir_aprovacao` | `/inbox/<rid>/<acao>/` | T+D+E (+broker T112) | OK (T112) |
| interface_no_code.conhecimento `melhorar_texto` | `/api/melhorar-texto/` | T | OK |
| interface_no_code.conhecimento `listar_conhecimento` | `/api/listar-conhecimento/` | T em `empresa`; **—** em `departamento`/`agente` | **VAZ** (filtra só `department_id`/`agent_template_id`) |
| interface_no_code.conhecimento `upload_conhecimento` | `/api/upload-conhecimento/` | T no tenant; ids de depto/template **—** | **LIG** |
| interface_no_code.views_tools (lista/form/testar/excluir) | `/tools-rest/*` | T | OK |
| interface_no_code.views_config (todas) | `/config/*` | T (+`requerir_supervisor`) | OK |
| interface_no_code.views_billing (todas) | `/billing/*`, `/config/llm/*` | T (+`requerir_tenant_admin`) | OK |
| interface_no_code.views_governanca (todas) | `/governanca/*` | T (+`requerir_tenant_admin`) | OK |
| interface_no_code.views_painel `painel_custos` | `/painel/` | T (+D se não admin) | OK |
| interface_no_code.views_painel `painel_seguranca` | `/painel/seguranca/` | T (+tenant admin) | OK |
| interface_no_code.views_equipe (org/contratar/mover) | `/equipe/*` | T (+S nos lookups) | OK* |
| interface_no_code.views_equipe `equipe_contratar` skills | POST `skills` | ids de `AgentSkill` sem validar tenant | **LIG** |
| interface_no_code.dashboard `home`/`painel_executivo` | `/`, `/painel/executivo/` | T | OK |
| interface_no_code.orquestracao | `/orquestracao/` | T (workflows); sessões via templates do wf | OK |
| interface_no_code.auth `registro` | `/registro/` | — (onboarding; fora de tenant) | OK (produto) |
| interface_no_code.admin `super_admin_portal` | portal | SU | OK |
| agent_designer `designer_list`/`criar_agente_wizard` | `/designer/*` | T | OK* |
| agent_designer `criar_agente_wizard` POST mcp/plugins/skills | POST lists | ids sem validar tenant | **LIG** |
| agent_designer `editar_agente` | `/designer/<tid>/editar/` | S+T | OK* (m2m `set()` ids **LIG**) |
| agent_designer `compilar_skill` | `/designer/<tid>/compilar/` | **—** (`AgentTemplate` por pk; só `login_required`) | **IDOR** |
| agent_designer `status_agente` | `/designer/<tid>/<acao>/` | S | OK |
| agent_designer.views_auditoria `auditoria_agente` | `/designer/<tid>/auditoria/` | S | OK |
| agent_designer.views_chat_teste (ambas) | `/designer/<tid>/chat-teste*` | T (`department__tenant`) | OK |
| agent_designer.views_agendamento `agendamentos_agente`/`novo`/`execucao_detalhe` | `/designer/<tid>/agendamentos/*` | S | OK |
| agent_designer.views_agendamento `agendamento_status`/`executar` | `.../<aid>/status|executar/` | filtra só `agent_template_id=template_id` (**—** scope) | **IDOR** |
| skills `skill_lista`/`skill_nova`/`skill_importar` | `/skills/*` | S / cria com `tenant` | OK |
| skills `skill_detalhe`/`editar`/`excluir`/`exportar`/`rollback` | `/skills/<sid>/*` | **—** (`Skill` por pk) | **IDOR** |
| skills `skill_toggle_ativa`/`toggle_primaria` | `/skills/link/<lid>/*` | **—** (`AgentSkill` por pk) | **IDOR** |
| skills `skill_compilar` | `/skills/compilar/<tid>/` | **—** (`AgentTemplate` por pk) | **IDOR** |
| skills `scoped_skills` (helper) | — | T (+depto ou admin) | OK (referência) |
| mcp_hub `mcp_lista`/`form`/`detalhe`/`toggle`/`desinstalar`/`testar`/`rotacionar` | `/mcp/*` | D (`department=depto`) | OK |
| mcp_hub presets `instalar`/`ativar` | `/mcp/presets/<pid>/*` | G (preset) + D (connector) | OK |
| mcp_hub `mcp_testar_preview` | `/mcp/testar-preview/` | D (temp no depto) | OK |
| ferramentas `ferramenta_*` (lista/form/detalhe/toggle/deletar) | `/ferramentas/*` | T (`tenant=depto.tenant`) | OK |
| ferramentas `biblioteca_tools` | `/ferramentas/biblioteca/` | G (ToolBus nativas) | OK |
| plugin `plugin_lista`/`detalhe`/`toggle`/`desativar` | `/plugins/*` | D | OK |
| plugin presets `ativar`/`detalhe_preset` | `/plugins/presets/*` | G (preset) + D (activation) | OK |
| a2a_hub (lista/form/detalhe/toggle/testar/importar) | `/a2a/*` | T (`tenant=depto.tenant`) | OK |
| auditoria `dashboard`/`sessao_timeline`/`sessao_grafo`/`relatorio_custos` | `/auditoria/*` | T (+supervisor) | OK |
| auditoria `exportar_csv`/`exportar_json` | `/auditoria/exportar/*` | T; só `login_required` (sem supervisor/governança) | **PERM** (T116) |
| super_admin (portal/tenants/super-users) | `/super-admin/*` | SU | OK |
| mcp/ferramentas/plugin **criar** connector com depto | POST | T+D no create | OK |

\* = atenção a ids de `mcp_servers`/`plugins`/`skills` vindos do POST (ver **LIG**).

**Resumo de pendências para T113:**

1. **IDOR (pk sem escopo):** `skills` (detalhe/editar/excluir/exportar/rollback/toggles/compilar), `agent_designer.compilar_skill`, `agendamento_status`/`agendamento_executar`.
2. **VAZ:** `listar_conhecimento` nos escopos `departamento` e `agente`.
3. **LIG:** `upload_conhecimento` (ids depto/template), wizard designer/equipe (mcp/plugins/skills no POST).
4. **PERM:** export de auditoria (cobre em T116).

Catálogos globais (presets MCP/plugin, ToolBus nativas, skills de sistema) permanecem sem tenant por design; connectors/activations/skills de dados sempre herdam tenant/departamento no create.

### 3.2 Baseline reproduzível do ambiente (T102)

Fonte da verdade do ambiente "do zero" — enquanto T103 não alinha README/AGENTS, vale esta tabela.

| Item | Fonte da verdade | Estado |
|---|---|---|
| Python | `requires-python = ">=3.13"` (`pyproject.toml`) | travado |
| Dependências | `uv` + `uv.lock` versionado — `uv sync --frozen --group dev` | lock congelado |
| Lint/format | `ruff>=0.16` (grupo dev) · `select=["E9","F63","F7","F82","F811"]` · `line-length=100` | ativo |
| Testes | `pytest` + `pytest-django` (grupo dev) · settings `harness_base_pme.settings.dev` · `--reuse-db` | **adiado** (rodada única final, §11) |
| Banco do Django | `DATABASE_URL` (`settings/base.py:126`); default SQLite local; Postgres `pgvector/pgvector:pg16` via compose/`.env.example` | os dois perfis |
| Camada vetorial (pgvector) | `POSTGRES_HOST/PORT/DB/USER/PASSWORD` lidos direto em `rag/base_vetorial_pgvector.py:31` (defaults = compose) | serviço do CI |
| Cache/fila | Redis 7 (`redis:7-alpine`); dev roda `CELERY_TASK_ALWAYS_EAGER=True` (`settings/dev.py`) | dev sem Redis |
| RAG | ChromaDB local (`CHROMA_DB_PATH`) + Neo4j 5.26 (compose) + `fastembed` | opcional ao chat |
| Observabilidade | Phoenix/OTel por flag (`OTEL_HABILITADO=False`, `PHOENIX_HABILITADO=False`) | desligado no dev |
| Template de env | `.env.example` versionado (placeholders, sem segredos reais; T104 cuida dos seeds) | ok |
| CI | `.github/workflows/ci.yml`: `uv sync --frozen` → `manage.py check` → `makemigrations --check --dry-run` → `pytest -q`, com serviço `pgvector/pgvector:pg16` e `DJANGO_SECRET_KEY=ci-not-a-secret` | ativo |

**Do zero (ambiente limpo):**

```bash
uv sync --frozen --group dev      # 1. dependências (lock congelado)
cp .env.example .env              # 2. env (placeholders)
docker compose up -d postgres redis  # 3. serviços (Neo4j só p/ RAG híbrido)
uv run python manage.py check     # 4. configuração
uv run python manage.py migrate   # 5. esquema
uv run python manage.py runserver 127.0.0.1:8000
```

**Baseline de testes — PENDÊNCIA registrada (§11, amenda Gate 0):** o comando
canônico é `uv run python -m pytest --tb=short`; a execução está adiada para a
rodada única de validação final fornecida pelo responsável. Ausência de
resultado aqui **não** é aprovação implícita (§9).

Estado do Gate 0 sob esta ação: ✅ dependências reproduzíveis via lock; ✅ chaves
de teste sem segredo real (`.env.example` com placeholders; CI com
`ci-not-a-secret`); ⬜ "ambiente limpo instala todas as dependências" e
"baseline de testes está registrado" só se confirmam na rodada final.

## 4. Invariantes obrigatórias

Nenhuma liberação de produção poderá violar os invariantes abaixo:

1. **INV-01:** toda requisição autenticada possui um tenant resolvido a partir do usuário.
2. **INV-02:** toda operação de negócio filtra tenant e department antes de ler ou alterar dados.
3. **INV-03:** toda sessão pertence ao employee, department e tenant que a criaram.
4. **INV-04:** um agent template só pode executar se estiver no estado, department e tenant permitidos.
5. **INV-05:** nenhuma tool mutável executa sem decisão de política e, quando exigida, aprovação humana válida.
6. **INV-06:** uma decisão `forbidden`, `denied` ou expirada nunca resulta em execução da ferramenta.
7. **INV-07:** qualquer chamada externa passa por catálogo, allowlist, egress e auditoria.
8. **INV-08:** chaves, tokens, headers e senhas não são persistidos em texto puro.
9. **INV-09:** cada chamada LLM registra modelo, tenant, department, sessão, tokens, custo e duração.
10. **INV-10:** cada tool call registra argumentos sanitizados, resultado sanitizado, status, duração e decisão de autorização.
11. **INV-11:** cache de grafo, embeddings, RAG, LLM e ferramentas nunca cruza tenant ou department.
12. **INV-12:** falha de worker termina em estado terminal observável (`FAILED`) ou retry idempotente documentado.
13. **INV-13:** o frontend não executa HTML vindo de mensagens, respostas de LLM ou trace.
14. **INV-14:** migrations são aplicadas antes de o servidor atender tráfego.
15. **INV-15:** produção falha no startup quando chave, banco, Vault, health ou configuração crítica estiver ausente.
16. **INV-16:** o estado do grafo acumula histórico de mensagens (reducer `add_messages` real, não `LastValue`) e o frontend renderiza apenas HTML escapado.

## 5. Ciclos e fluxos que serão fechados

### 5.1 Ciclo de tenant, matriz e filial

```text
autenticação
  -> employee
  -> department/filial
  -> tenant/PME
  -> escopo obrigatório
  -> operação autorizada
  -> auditoria
```

Nenhum fluxo pode consultar `Tenant.objects.all()`, `Department.objects.all()` ou `AgentSession.objects.get(pk=...)` sem restringir o escopo permitido.

### 5.2 Ciclo de vida do agente

```text
RASCUNHO
  -> PRONTO
  -> ATIVO
  -> PAUSADO
  -> DESATIVADO
```

`ATIVO` só pode ser alcançado quando `diagnostico_prontidao()` estiver vazio. Alteração de skill, persona, objetivos, modelo ou gates deve invalidar a compilação ou exigir nova validação.

### 5.3 Ciclo do chat

```text
nova sessão
  -> RUNNING
  -> processando entrada
  -> assembling prompt
  -> LLM
  -> tool segura ou gate
  -> continuação do ciclo
  -> COMPLETED
```

Falhas devem resultar em:

```text
RUNNING/WAITING_FOR_APPROVAL
  -> FAILED
```

Não é permitido deixar a sessão em `RUNNING` indefinidamente após exceção, timeout ou cancelamento.

### 5.4 Ciclo de ferramenta mutável

```text
tool call do LLM
  -> catálogo de ferramentas
  -> agent allowlist
  -> department/tenant policy
  -> risk classification
  -> ExecutionRequest
  -> WAITING_FOR_APPROVAL
  -> decisão autorizada
  -> retomada da mesma sessão
  -> execução
  -> ToolMessage
  -> próxima resposta do LLM
```

Negação, edição de payload, expiração ou falta de permissão não podem executar a ação original.

### 5.5 Ciclo RAG

```text
upload
  -> PENDING
  -> leitura e extração
  -> chunks
  -> embedding com configuração da PME
  -> índice com tenant/department/agent
  -> INDEXED
  -> busca isolada
```

Falha de indexação deve ficar visível em `FAILED`, com erro sanitizado e possibilidade de reprocessamento.

### 5.6 Ciclo assíncrono

```text
transaction.commit
  -> Celery task
  -> claim/idempotency check
  -> execução
  -> persistência de estado
  -> concluído ou retry
  -> status terminal
```

Cada tarefa deve ser segura para reexecução. O retry não pode duplicar tool call, custo, aprovação ou mensagem do usuário.

### 5.7 Ciclo de auditoria e observabilidade

```text
evento de runtime
  -> trace
  -> custo
  -> live_status
  -> dashboard
  -> exportação autorizada
  -> retenção por tenant
```

Traces, custos, logs, aprovações e RAG devem ser escopados e exportados somente a quem tem permissão de auditoria.

## 6. Backlog de ações

As ações antigas da feature 008 permanecem válidas. As novas ações começam em `T100` para evitar colisões.

### Fase 0 — Escopo, baseline e preparação

| ID | Ação | Depende de | Critério de conclusão |
|---|---|---|---|
| T100 | Formalizar a matriz `Tenant -> Department -> Employee` e a regra matriz/filial | - | Decisão registrada e validada no documento |
| T101 | Inventariar todos os endpoints que recebem `tenant_id`, `department_id` ou `agent_template_id` | T100 | Matriz de escopo por endpoint |
| T102 | Criar baseline reproduzível de dependências, banco, Redis, RAG e testes | T100 | Ambiente limpo documentado |
| T103 | Corrigir claims conflitantes de versão, testes e app names | - | README, metadata e AGENTS alinhados |
| T104 | Definir dados de demonstração sem credenciais reais | T100 | Seed não contém segredos ou estado de outro tenant |

### Fase 1 — Isolamento e autorização (P0)

| ID | Ação | Depende de | Critério de conclusão |
|---|---|---|---|
| T110 | Validar ownership e tenant no POST de mensagens do chat | T100 | Usuário A não envia mensagem para sessão de B |
| T111 | Validar ownership no relatório, AJAX, retry e encerramento de sessão | T100 | IDOR negativo coberto por testes |
| T112 | Restringir `ExecutionRequest` por tenant, department, approver e estado | T100 | Aprovação cross-tenant e duplicada é negada |
| T113 | Corrigir escopo de skills, designer, RAG, auditoria, A2A e agendamentos | T101 | Testes negativos por tenant e filial |
| T114 | Corrigir `TenantScopedManager` ou impedir seu uso como se fosse escopo automático | T101 | Query sem escopo é bloqueada ou exigir justificativa técnica |
| T115 | Validar papéis de administrador de matriz, filial, supervisor e funcionário | T100 | Matriz de permissões executável |
| T116 | Corrigir escopo de exportações de auditoria | T113 | Usuário sem permissão não exporta dados |
| T117 | Corrigir escopo de sessões de sistema e agendamentos | T113 | Relatório de sessão protege matriz/filial |

### Fase 2 — Ciclo do agente e aprovação (P0)

| ID | Ação | Depende de | Critério de conclusão |
|---|---|---|---|
| T120 | Unificar o contrato `ExecutionRequest` e `AgentSession` | T110, T112 | Cada request pendente referencia a sessão correta |
| T121 | Fazer o Inbox decidir e agendar a retomada da mesma sessão | T120 | Aprovação retoma a sessão original |
| T122 | Bloquear execução quando o broker retornar `forbidden` ou `denied` | T120 | Teste garante zero tool execution |
| T123 | Fazer rejeição produzir resposta final e motivo para o usuário | T121 | Sessão não fica em RUNNING após negação |
| T124 | Garantir que payload editado seja realmente usado na execução | T121 | Argumentos originais não sobrevivem à edição |
| T125 | Tornar aprovação idempotente e resistente a retry | T121 | Reenvio não duplica execução/auditoria |
| T126 | Corrigir estados `WAITING_FOR_APPROVAL`, retry, cancelamento e timeout | T121, T125 | Toda sessão termina em estado observável |
| T127 | Corrigir limite de turnos quando a última resposta ainda contém tool call | T126 | Nenhuma sessão fica presa em RUNNING |

### Fase 3 — Governança de ferramentas e segurança (P0)

| ID | Ação | Depende de | Critério de conclusão |
|---|---|---|---|
| T130 | Criar catálogo único para built-in, REST, MCP e plugins | T113 | Toda tool tem schema, categoria, risco e escopo |
| T131 | Aplicar a mesma allowlist e gate a todas as fontes | T130 | Tool dynamic mutável não escapa de aprovação |
| T132 | Tornar a decisão do broker obrigatória antes do `FerramentaNode` | T122, T130 | Gate é fail-closed |
| T133 | Restringir MCP STDIO a comandos aprovados e ambiente isolado | T130 | Não há execução arbitrária no host |
| T134 | Aplicar filtro de egress a REST, MCP, A2A e web | T130 | URLs internas/metadata endpoints são bloqueados |
| T135 | Isolar filesystem e DuckDB por tenant/department | T113 | Teste de acesso cruzado é bloqueado |
| T136 | Integrar o sandbox real ao runtime | T133, T135 | Execuções externas não usam o processo principal |
| T137 | Remover segredos de headers, RAG, A2A e configuração de plugins | T104 | Scan de segredo não encontra chave em texto puro |
| T138 | Corrigir a implementação de `comm_skill` ou declarar que é stub | T120 | Nenhuma ação é apresentada como executada sem estar implementada |

### Fase 4 — RAG, modelo, custo e requisitos (P1)

| ID | Ação | Depende de | Critério de conclusão |
|---|---|---|---|
| T140 | Tornar RAG explicitamente opt-in e com status de saúde | T102, T130 | Chat informa RAG desligado ou indisponível |
| T141 | Corrigir pacote, host, conexão e schema de embeddings | T102 | Ambiente limpo indexa e busca documento |
| T142 | Resolver dimensão e modelo por tenant/department | T141 | Nenhum modelo produz dimensão incompatível |
| T143 | Corrigir cache de embeddings e consulta RAG por tenant | T141 | Teste de isolamento entre duas PMEs |
| T144 | Fazer o upload de conhecimento processar `PENDING` | T140 | Documento chega a `INDEXED` ou `FAILED` |
| T145 | Respeitar o modelo configurado no `AgentTemplate` | T130 | Agente usa o modelo selecionado no cadastro |
| T146 | Persistir trace e custo de cada chamada LLM do runtime real | T145 | Dashboard mostra tokens, modelo, duração e custo |
| T147 | Atualizar orçamento do tenant e bloquear início quando excedido | T146 | Gasto e limite são consistentes |
| T148 | Integrar requirements, anti-runaway e output schema | T127, T146 | Regras configuradas são aplicadas no grafo real |
| T149 | Integrar verificação de artefato ao pós-processo | T148 | Falha de verificação é registrada e visível |
| T150 | Corrigir response contracts de A2A e multiagente | T148 | Delegação não perde `content` ou estado |

### Fase 5 — Chat e frontend (P1)

| ID | Ação | Depende de | Critério de conclusão |
|---|---|---|---|
| T160 | Permitir continuação de conversa após `COMPLETED` | T127 | Segunda mensagem continua a mesma sessão |
| T161 | Corrigir polling para `WAITING_FOR_APPROVAL`, `FAILED` e retry | T121 | UI acompanha todos os estados |
| T162 | Tornar polling relativo ao path configurado | T161 | Instalação em subpath continua funcionando |
| T163 | Sanitizar Markdown/HTML e resposta de LLM | T160 | Payload malicioso não executa script no navegador |
| T164 | Exibir erro real no contexto do template | T126 | Usuário recebe causa sanitizada |
| T165 | Corrigir sanitfona por mensagem e preservar trace por execução | T146 | Cada resposta exibe seu próprio trace |
| T166 | Corrigir rotas de chat-teste do designer | T100 | Chat-teste e logs resolvem para views corretas |
| T167 | Corrigir logs do designer para os campos reais de `SessionStep` | T166 | Endpoint retorna dados válidos |

### Fase 6 — Produção, operação e dados (P0)

| ID | Ação | Depende de | Critério de conclusão |
|---|---|---|---|
| T170 | Declarar `gunicorn` e `pgvector` em dependências e lock | - | Build limpo instala tudo |
| T171 | Adicionar endpoint de health da aplicação | T170 | Docker healthcheck retorna 200 |
| T172 | Configurar `STATIC_ROOT` e servir arquivos estáticos | T170 | CSS/JS funcionam com `DEBUG=False` |
| T173 | Adicionar serviço/janela de migrations | T171 | Banco novo é migrado antes do tráfego |
| T174 | Adicionar `celery-beat` para agendamentos e compliance | T171 | Agendamentos executam automaticamente |
| T175 | Fazer settings de produção falharem com secret key, hosts e DB inseguros | T170 | Startup inválido não abre servidor |
| T176 | Implementar Vault de produção ou bloquear `VAULT_MODE=mock` | T137 | Produção não usa mock silenciosamente |
| T177 | Remover portas públicas de PostgreSQL, Redis, Neo4j e Phoenix | T170 | Serviços internos não expõem portas do host |
| T178 | Fechar rede de egress e alinhar Docker, `.env.example` e settings | T134, T175 | Nomes de variáveis são coerentes |
| T179 | Remover estado runtime do Git e ampliar `.dockerignore` | T102 | Imagem não contém banco, checkpoint ou chaves |
| T180 | Corrigir seed de planos, tenants, departments e onboarding interno | T104 | Ambiente novo tem dados mínimos válidos |
| T181 | Corrigir retenção para ser estrita por tenant e cobrir todas as tabelas | T116 | Compliance não apaga dados de outro tenant |
| T182 | Corrigir observabilidade, OTEL/Phoenix e logs de auditoria | T146, T174 | Eventos chegam ao destino configurado |

### Fase 7 — Qualidade, release e documentação (P0/P1)

| ID | Ação | Depende de | Critério de conclusão |
|---|---|---|---|
| T190 | Adicionar CI com Django check, migration check, testes e lint | T170, T173 | Pipeline impede regressão |
| T191 | Adicionar typecheck e lint ou registrar decisão explícita de ausência | T190 | Qualidade estática reproduzível |
| T192 | Criar testes E2E do fluxo completo de agente | T121, T131, T146 | Cenário real é verde em CI |
| T193 | Criar testes cross-tenant e matriz/filial | T113, T133, T135 | Isolamento é demonstrado |
| T194 | Criar smoke test de build Docker, migrations, health e chat | T171, T173, T192 | Artefato de release reproduzível |
| T195 | Corrigir versão, metadata, pacote e documentação de distribuição | T103, T170 | Release identifica versão e arquivos reais |
| T196 | Atualizar README, AGENTS e claims de conformidade | T181, T182, T195 | Documentação não afirma capacidades não verificadas |
| T197 | Definir procedure de backup, restore e rollback | T171, T173, T179 | Recuperação é testável |
| T198 | Definir procedure de upgrade e retenção de dados | T197 | Release upgrade é reversível |

## 7. Protocolo de correção e aprovação

Cada ação seguirá o mesmo ciclo:

```text
PENDENTE
  -> ESCOPO CONFIRMADO
  -> IMPLEMENTADA
  -> TESTADA
  -> APROVADA
  -> CONCLUÍDA
```

### Regras

1. Só uma ação pode estar em implementação por vez.
2. Antes da ação, executar o conjunto mínimo de testes relacionados e registrar o baseline.
3. A ação deve ter escopo fechado; não “melhorar” código adjacente sem ação própria.
4. Depois da ação, executar testes direcionados, lint/typecheck quando disponíveis e smoke test se houver mudança de fluxo.
5. Nenhuma ação avança se houver teste falhando, migration drift, vazamento cross-tenant ou alteração não autorizada no banco.
6. O responsável aprova ou rejeita a ação com base no resultado.
7. Somente após aprovação a próxima ação começa.
8. Ações de segurança têm prioridade sobre UX, refatoração e expansão de recursos.
9. Ações que alterem schema ou contrato público precisam de uma revisão específica antes da implementação.
10. O documento e o `actions.md` são atualizados ao encerrar cada ação.

## 8. Portões de liberação

### Gate 0 — Escopo e ambiente

- [ ] Tenant, matriz, filial e papéis definidos.
- [ ] Ambiente limpo instala todas as dependências.
- [ ] Banco, Redis e chaves de teste são configurados sem segredo real.
- [ ] Baseline de testes está registrado.

### Gate 1 — Isolamento

- [ ] Nenhum endpoint aceita escopo do cliente sem validação.
- [ ] Sessões, agentes, skills, RAG, tools, auditoria e agendamentos respeitam tenant/department.
- [ ] Testes cross-tenant e matriz/filial passam.
- [ ] Cache e checkpointer não compartilham estado indevido.

### Gate 2 — Chat e agentes

- [ ] Chat simples completa o ciclo com LLM real ou provider de teste controlado.
- [ ] Tool segura executa e audita.
- [ ] Tool mutável aprova, retoma e conclui a mesma sessão.
- [ ] Rejeição, retry, timeout e cancelamento terminam corretamente.
- [ ] Trace, custo, live status e mensagem final são persistidos.

### Gate 3 — Produção

- [ ] Docker build funciona em ambiente limpo.
- [ ] Migrations, healthcheck, static files, Celery e beat funcionam.
- [ ] Vault e secrets de produção são obrigatórios.
- [ ] RAG, integrações e egress estão liberados e monitorados.

### Gate 4 — Release

- [ ] Backup e restore testados.
- [ ] Upgrade e rollback documentados.
- [ ] CI verde.
- [ ] Versão, changelog, documentação e artefatos coerentes.
- [ ] Aprovação final do responsável registrada.

## 9. Testes obrigatórios por área

| Área | Testes mínimos |
|---|---|
| Autorização | Usuário A não acessa sessão/agente/recurso de B |
| Matriz/filial | Departamento A não lê nem executa para departamento B |
| Chat | Resposta simples, tool segura, retry, cancelamento e continuação |
| Aprovação | Aprovar, rejeitar, editar, expirar, repetir e tentar bypass |
| Ferramentas | Built-in, REST, MCP, plugin e tool inexistente |
| RAG | Indexação, busca, falha, dimensão e isolamento |
| Runtime | Retry LLM, limite de turnos, checkpointer e crash recovery |
| Auditoria | Eventos, custos, exportação e retenção por tenant |
| Operação | Docker, migrations, health, worker, beat e restart |
| Frontend | Markdown malicioso, polling, estados de aprovação e subpath |

### Comandos de validação por ação

Executar no ambiente controlado da feature, registrando o resultado ao lado da ação:

```bash
uv run python manage.py check
uv run python manage.py makemigrations --check --dry-run
uv run python -m pytest <testes-direcionados> --tb=short
```

Depois da ação, executar também a suíte do módulo afetado:

```bash
uv run python -m pytest <modulo>/tests/ --tb=short
```

A validação final de uma ação que altera fluxo, banco, Docker ou configuração deverá incluir, quando aplicável:

```bash
uv run python -m pytest --tb=short
docker build -t harness-base-pme:validacao .
```

Lint, typecheck, scan de segredos e smoke tests serão adicionados como comandos obrigatórios quando T190/T191 forem concluídos. Até lá, a ausência desses comandos deve ser registrada como pendência, nunca como aprovação implícita.

## 10. Primeiro ciclo recomendado

Após aprovação deste documento, a primeira correção será **T110 — validação de ownership no POST do chat**, porque é um IDOR direto no caminho principal e permite validar o padrão de escopo que será reutilizado nos demais endpoints.

A sequência inicial será:

```text
T110
  -> teste negativo de sessão alheia
  -> aprovação do responsável
T111
  -> teste de relatório, retry, AJAX e encerramento
  -> aprovação do responsável
T112
  -> teste de aprovação cross-tenant
  -> aprovação do responsável
```

Não será feita uma refatoração ampla ou uma correção paralela de outro módulo antes de T110 ser aprovada.

## 11. Registro de aprovação

| Item | Estado | Data | Aprovador |
|---|---|---|---|
| Escopo multi-tenant matriz/filial | Aprovado | 2026-09-24 | Responsável (aprovação do documento) |
| Hierarquia Tenant/Department/Employee | Aprovado | 2026-09-24 | Responsável (aprovação do documento) |
| Prioridade P0 | Aprovado | 2026-09-24 | Responsável (aprovação do documento) |
| Protocolo de uma ação por vez | Aprovado | 2026-09-24 | Responsável (aprovação do documento) |
| T110 como primeira correção | Aprovado | 2026-09-24 | Responsável (início autorizado) |

### Amenda de processo (2026-09-24)

A validação de testes foi **consolidada em rodada única conjunta ao final de todas as correções**, a pedido do responsável, devido ao custo de memória/execução de rodar a suíte repetidamente. Até lá, cada ação é registrada como `IMPLEMENTADA` (marcada `[~]` no `actions.md`) e nenhuma avança para a validação final sem revisão estática prévia (sintaxe e leitura do diff). O responsável fornece o comando de validação conjunta.

### Registro de implementação — T101 e T113 (2026-09-24)

**T101 (concluída):** matriz gravada em §3.1; cobre chat, inbox, sessão, conhecimento, tools-rest, config, billing, governança, painel, equipe, dashboard, orquestração, designer, agendamentos, skills, MCP, ferramentas, plugins, A2A, auditoria e super_admin.

**T113 (implementada, aguardando validação conjunta):**

| Achado | Correção | Arquivo |
|---|---|---|
| IDOR skills (detalhe/editar/excluir/exportar/rollback) | `scoped_skills(request)` no `get_object_or_404` | `skills/views.py` |
| IDOR toggles `AgentSkill` | filtro `skill__in=scoped_skills` + `agent_template__in=scoped_templates` | `skills/views.py` |
| IDOR `skill_compilar` | `scoped_templates(request)` | `skills/views.py` |
| IDOR `compilar_skill` do designer | `scoped_templates` + `requerir_supervisor` | `agent_designer/views.py` |
| IDOR `agendamento_status`/`executar` | resolve `template` via `scoped_templates` e filtra `agent_template=template` | `agent_designer/views_agendamento.py` |
| VAZ `listar_conhecimento` (depto/agente) | adiciona `tenant=tenant` nos filtros | `interface_no_code/views/conhecimento.py` |
| LIG `upload_conhecimento` | valida `Department`/`AgentTemplate` do tenant antes do create | `interface_no_code/views/conhecimento.py` |
| LIG mcp/plugins/skills no wizard do designer | `set()`/create só com ids validados por tenant/`scoped_skills` | `agent_designer/views.py` |
| LIG mcp/skills no wizard de equipe | ids filtrados por `tenant`/`scoped_skills` | `interface_no_code/views_equipe.py` |

Fora do T113 (encaminhados): export de auditoria → T116; sessões de sistema/agendamentos de execução ampla → T117.

**T114 (implementada, aguardando validação conjunta):**

- `TenantScopedManager` documentado como **helpers** (não escopo automático): docstring de módulo e de classe corrigidas (a docstring anterior mentia — "obriga o filtro").
- Novo escape explícito `.unscoped()` para leitura cross-tenant deliberada (super_admin/seeds/migrações), com exigência de justificativa no ponto de chamada.
- `multi_tenant/README.md` atualizado com o padrão correto e o anti-padrão.
- Teste `test_tenant_scoped_manager_nao_filtra_automaticamente` documenta `count()` sem escopo vs `.tenant()`/`.unscoped()` (rodar na validação conjunta).

**T115 (implementada, aguardando validação conjunta):**

- `Department.kind` (`matriz`/`filial`/`departamento`) + `Department.matriz` (FK self p/ filial→matriz), com `CheckConstraint` `department_kind_matriz_consistente` e migration `multi_tenant/migrations/0008_department_kind_matriz.py`.
- Matriz de papéis **executável** em `multi_tenant/papeis.py`: `Papel` (admin_pme, admin_matriz, supervisor_filial, funcionario, auditor), `Capacidade`, `MATRIZ_PAPEIS`, `papel_do`, `pode`, `departments_no_escopo`.
- `interface_no_code/permissoes_ui.py`: `e_admin_matriz`, `pode_capacidade`; `scoped_templates` usa `departments_no_escopo` (admin matriz vê matriz+filiais; PME vê tudo).
- `DepartamentoForm`: campos `kind`/`matriz` + validação de consistência e tenant.
- Testes: `test_matriz_papeis_executavel`, `test_department_kind_matriz_check_constraint` (rodar na validação conjunta).

**T116 (implementada, aguardando validação conjunta):**

- `exportar_csv`/`exportar_json` trocam `login_required` por `requerir_auditoria` (supervisor/superuser/governance `pode_ver_auditoria`).
- `_verificar_permissao_auditoria` agora aceita também supervisor (`e_supervisor`), alinhando matriz de papéis (T115).
- Testes negativos: `test_exportar_csv_negado_sem_permissao`, `test_exportar_json_negado_sem_permissao`.

**T117 (implementada, aguardando validação conjunta):**

- `relatorio_sessao`: sessão de sistema (`employee=None`) exige `agent_template.department` no escopo de `departments_no_escopo` (matriz/filial/departamento T115); employee nulo no request → 403.
- Sessão de funcionário continua: só o dono + mesmo tenant.
- Agendamentos: escopo já coberto em T113 via `scoped_templates` em `agent_designer/views_agendamento.py` (list/novo/status/executar/execucao_detalhe).
- Teste: sessão de sistema em filial alheia → 403; mesma department → 200.

**T120 (implementada, aguardando validação conjunta):**

- `ExecutionRequest.session` FK → `AgentSession` (nullable, `SET_NULL`), índices `(tenant,status)` e `(session,status)`; migration `multi_tenant/migrations/0009_executionrequest_session.py`.
- `ExecutionBroker.dispatch(..., session=...)` resolve session (objeto ou pk) ou `payload.session_id`; retorna `session_id` no resultado.
- `approve_request` e `list_pending_requests` expõem `session_id`.
- Gate/runtime passam `session=estado["session_id"]` no dispatch; inbox lista `session_id`.
- Testes: `test_execution_broker_vincula_request_a_sessao_do_agente`, `test_execution_broker_resolve_sessao_via_payload_session_id`.

**T121 (implementada, aguardando validação conjunta):**

- `decidir_aprovacao` (ExecutionRequest) agenda `retomar_sessao.delay` na **mesma** `session` do pedido via `transaction.on_commit` (`_agendar_retomada`), só se status `WAITING_FOR_APPROVAL`.
- Decisão inclui `aprovado`, `motivo`, `session_id` e, no editar, `edited_payload`.
- `RuntimeReact.retomar`: se o `ExecutionRequest` já está `approved`/`denied`, **não** re-aprova (evita dupla aprovação do Inbox); payload editado vira `payload`/`args` no resume.

**T123 (implementada, aguardando validação conjunta):**

- `GateNode` rejeitado sem tools restantes → `AIMessage` final com motivo (`Ação não autorizada: ...`), sem tool_calls presas.

**T124 (implementada, aguardando validação conjunta):**

- `GateNode` aprovado com `edited_payload.args` mescla args nas tools exigidas antes do resume.

**T122 (implementada, aguardando validação conjunta):**

- Fail-closed em 3 camadas: `GateNode` (sem runtime/pedido/broker `denied|forbidden|not_found` → rejeita sem interrupt), `AposGateNode` (END se status bloqueado ou `executar is False`), `FerramentaNode` (`_bloquear` → ToolMessage sem `invoke`).
- `RuntimeReact.retomar`: resultado do broker `denied|forbidden` força `aprovado=False`/`executar=False`; pedido já `denied` no banco idem; `approved` só executa se decisão humana aprovou.

**T125 (implementada, aguardando validação conjunta):**

- `ExecutionBroker.approve_request`: `transaction.atomic` + `select_for_update`; se `status` em `approved|denied|completed|failed` → retorna o resultado gravado com `idempotent=True`, **sem** novo `ApprovalRecord`/`ExecutionAuditRecord` e sem flip de decisão.
- `retomar_sessao`: claim CAS `WAITING_FOR_APPROVAL → RUNNING` (só um concurrent prossegue); falha devolve o claim para retry; reenvio com sessão já em outro status → `IGNORADO`.
- Inbox `decidir_aprovacao`: pedido `denied|completed|failed` não redecide; double-click em `approved` só reagenda retomada; `editar` não sobrescreve payload em reenvio idempotente.
- Teste: `test_execution_broker_aprovacao_idempotente_sem_duplicar_auditoria`.

**T126 (implementada, aguardando validação conjunta):**

- Novo `agente_runtime/services/estado_sessao.py`: `finalizar_sessao` (CAS não-terminal → `COMPLETED`/`FAILED` + `finished_at` + `terminal_motivo`), `reabrir_para_retry` (CAS `FAILED → RUNNING`), `expirar_sessoes_presas` (sweeper).
- `tasks.py`: `soft_time_limit=300s` em `executar_sessao`/`retomar_sessao`; retries esgotados → `finalizar_sessao(..., "FAILED")` (não deixa `RUNNING`/`WAITING` órfã); `SoftTimeLimitExceeded` → `FAILED`; nova task `expirar_sessoes` no beat (5 min).
- `_persistir`: terminal é imutável (não sobrescreve `COMPLETED`/`FAILED`); fim de invoke sem interrupt nunca grava `RUNNING` não-terminal (usa `COMPLETED`; refinamento de mensagem em T127).
- Views chat: `nova_sessao` sem mensagem nasce `COMPLETED`; `retry_sessao` e `encerrar_sessao` via claim CAS do serviço.
- Testes: `agente_runtime/tests/test_estado_sessao.py` (finalizar, reabrir, encerrar WAITING, sweeper).

**T127 (implementada, aguardando validação conjunta):**

- `DecidirNode`: rota `limite` quando há `tool_calls` e (a) o teto absoluto `max_turns` foi atingido, ou (b) o input atual atingiu `limite_aviso_turnos` (aviso não-bloqueante por input, configurado pelo admin). Senão roteia `gate`/`END`. `END` nunca é atingido com `tool_calls` pendentes.
- Novo `LimiteNode` (`nodes/limite_node.py`): dois modos.
  1. **Aviso por input (não bloqueante, pausável):** quando `turno - turno_inicio_input >= limite_aviso_turnos` e ainda não avisou neste input, substitui a última AIMessage por final sem `tool_calls`, `status=COMPLETED`, `terminal_motivo = "pausa por aviso de turnos do input (resumível)"`, avisa o humano "continuar ou reformular?" (`pode_continuar=True`). A marca `aviso_turnos_input_enviado` evita repetir o aviso dentro do mesmo input; é reiniciada em cada novo `rodar` (novo input do usuário).
  2. **Teto absoluto de segurança (bloqueio definitivo):** quando `current_turn >= max_turns` (rede contra loop infinito), `status=COMPLETED`, `terminal_motivo = "limite absoluto de N turnos atingido"`, `pode_continuar=False`.
- Grava step `limite_turnos` no `live_status` (com flags `eh_aviso_por_input`, `turnos_input`, `pode_continuar`) e `SessionIO` (`gate_output`); wire em `graph_cache` (`agente --decidir--> limite --> END`).
- `EstadoReact` ganhou `turno_inicio_input: int`, `aviso_turnos_input_enviado: bool` e `limite_aviso_turnos: int | None` — chaves declaradas no schema para o LangGraph não descartar updates; `_estado_inicial` reseta `turno_inicio_input = current_turn` e `aviso_turnos_input_enviado = False` a cada novo input do usuário.
- `_persistir` rede de segurança: caminho `RUNNING` chama `_fechar_tool_calls_pendentes` **somente se a última mensagem** for AIMessage com `tool_calls` (mensagens intermediárias pareadas intocadas; no-op grava nada), e sincroniza `resultado["status"]` para o `state_data`.
- Testes: `test_react_loop_max_turns_com_tool_call_pendente_fecha_sessao`, `test_fechar_tool_calls_pendentes_rede_seguranca_t127`, `test_fechar_tool_calls_pendentes_nao_toca_conversa_normal_t127`; novos testes em `agente_runtime/tests/test_aviso_turnos_input.py` (aviso por input, não repetição, teto absoluto, `pode_continuar`).
- Achado (fora do escopo da ação, registrar em INV): `EstadoReact.messages` usa `Annotated[list, "add_messages"]` (string) — o canal vira `LastValue`, não reducer; cada node substitui a lista inteira. Verificado no langgraph instalado (`_get_channels` → `LastValue`).

**T130 (implementada, aguardando validação conjunta):**

- `ferramentas/toolbus.py`: `ToolEspec.risco` (campo), `classificar_risco(categoria, requer_aprovacao)` (aprovacao→`alto`; rest/mcp/plugin→`medio`; demais→`baixo`), `registrar_tool(risco=None)` deriva automaticamente; export em `__all__`.
- `HARNESS_TOOLS` reconciliado com o catálogo (HARNESS ⊆ specs registradas): removidos `verificacao_execucao`, `llm_as_judge` (kit sem spec) e `formatar_texto`/`contar_palavras`/`extrair_regex`/`truncar_texto` (só em `ferramentas/nativos/tier3/`, pacote ainda não ligado — sem mudança de bind: nunca tiveram spec).
- Novo `ferramentas/catalogo.py`: `ItemCatalogo` (nome, descricao, esquema, categoria, risco, escopo, fonte, requer_aprovacao + `completos()`), `catalogo_agente(agente, contexto, incluir_mcp=False)` compõe builtin+REST+plugins (+MCP opcional, por custo de I/O), `specs_plugins()` é a fonte única das specs de plugin.
- `rest_bridge.carregar_rest_tools`: preenche `risco` via `classificar_risco("rest", ...)` (removido import morto de `registrar_tool`).
- `agente_runtime/ferramentas.py::_tools_de_plugins`: consome `specs_plugins` (montagem de plugin em um lugar só); allowlist do agente preservada.
- System message §3 (`_montar_system_message`): lista as tools pelo catálogo único (agora inclui tools de plugin no prompt, sempre filtradas pela allowlist).
- Testes: `ferramentas/tests/test_catalogo.py` (regras de risco, deriva por registro, 4 atributos em toda spec, HARNESS⊆catálogo, composição/ordenação, REST risco+escopo+isolamento de tenant, plugins vazio).
- Achado (não bloqueia T130; dívida registrada): `ferramentas/nativos/tier1-3` e `ferramentas/builtins/` continuam fora do import ativo (registro atual importa `tools_builtin`+`tools_nativos`); ligar `nativos/` exige diff contra os 25 specs ativos para não sobrescrever.

**T131 (implementada, aguardando validação conjunta):**

- `ferramentas/toolbus.py`: predicado único `ferramenta_permitida(nome, allowlist)` (HARNESS sempre; allowlist vazia = só HARNESS; não-vazia = HARNESS + listadas), exportado em `__all__`; `ToolBus.permitidas` delega a ele; `ToolBus.executar` **re-checa a allowlist** quando `contexto["tool_allowlist"]` está presente (fail-closed: audita `status=error` e devolve `{"erro": ...}`) — defesa em profundidade no ponto de execução.
- `agente_runtime/ferramentas.py::montar_tools`: REST e plugins filtrados pela **mesma** predicação no bind; o contexto recebe `tool_allowlist`; `_tools_de_plugins` reusa o `ToolBus` do pai (contexto único). MCP permanece fora desta regra (ver decisões).
- Gate único: `react_loop_helpers._requer_aprovacao(nome, estado=None)` — registry do ToolBus → `catalogo_agente` (REST/plugins); fonte desconhecida (MCP, nome fantasma) = `False` (não executável / decidida pelo escopo do servidor vinculado); falha de catálogo = **fail-closed `True`** (sem catálogo não há como afirmar que a ação é segura). `GateNode` delega (removida a cópia local) e passa `estado`.
- `_registrar_execucao_aprovacao` (helpers e `RuntimeReact`): usa `_requer_aprovacao(nome, estado)` — a versão anterior chamava `obter_ferramenta()` e quebraria com `FerramentaNaoEncontrada` para tools REST/plugins **dentro do gate** (crash evitado; PolicyRule passa a refletir `requer_aprovacao` das fontes dinâmicas).
- System message §3: mesma predicação do bind — o prompt lista exatamente o que o bind vincula (allowlist vazia ⇒ só HARNESS, inclusive contra REST/plugins).
- Testes: `ferramentas/tests/test_allowlist_fontes.py` (predicado único, recheck de execução com e sem chave, bind REST/plugins por allowlist, isolamento de tenant no bind, gate de fonte dinâmica, fail-closed com catálogo em falha) e `test_system_prompt_respeita_regra_unica_de_allowlist`.
- Decisões: (a) allowlist vazia = só HARNESS para builtin/REST/plugins (contrato já documentado no ToolBus, agora imposto em código); (b) MCP fora da regra de allowlist — não há UI de seleção de tools MCP, o escopo é o servidor vinculado (M2M) + gate de plano (`allow_external_mcp`); aprovação padrão de MCP segue `False`; (c) `auditoria.views._tool_requer_aprovacao` continua registry-only (métrica de conformidade; assinatura fixada por monkeypatch de teste) — dívida fora dos alvos da T131.
- Residual: tools MCP não passam por allowlist nem por `_requer_aprovacao` no gate (avaliar `catalogo_agente(incluir_mcp=True)` no gate se/when a UI ganhar seleção de tools MCP — custo de I/O por chamada).

**T132 (implementada, aguardando validação conjunta):**

- **Contrato gate→apos_gate corrigido**: `GateNode` sem ferramentas mutáveis agora devolve `{"aprovacao": {"status": "not_required", "aprovado": True, "executar": True}}` (antes `None`). Achado/correção de regressão do T123: com `aprovacao=None` o `AposGateNode` roteava `END` e ferramentas NÃO-mutáveis nunca executavam — `if not decisao` do AposGate agora é guarda real de corrupção de rota, não do fluxo normal.
- **Banco prevalece sobre o payload do resume**: pós-`interrupt`, o gate chama `_verificar_decisao_broker(ids do ciclo)` — todos os `ExecutionRequest` criados neste ciclo precisam estar `approved`; pendente/negado/ausente ⇒ `_rejeitar_por_bloqueio` (`status=forbidden`). A decisão aprovada é ligada ao estado via `decisao["execution_request_ids"]`.
- **`FerramentaNode` re-verifica por tool antes de invocar** (`_autorizada_por_broker`): tool mutável exige (a) aprovação humana no estado, (b) `execution_request_ids` do ciclo, (c) pedido `approved` no banco com `action` correspondente. Bloqueio devolve ToolMessage `Execução bloqueada: <motivo>`, log de warning e step `result=denied`; tool não-mutável segue sem consulta ao banco.
- Helpers novos em `react_loop_helpers.py`: `_verificar_decisao_broker(ids) -> motivo` e `_autorizada_por_broker(estado, nome) -> (bool, motivo)` — fail-closed em INV-05/INV-06.
- Testes: novo `agente_runtime/tests/test_gate_broker.py` (13 casos: contrato gate/apos-gate, verificação de broker por status/ids, bloqueio por tool); `test_react_loop.py` atualizado para o novo contrato — fixture `ambiente` ganha `GovernanceLevel(pode_executar_rotinas=True)` (aprovação de risco `high` exige governança), retomadas passam `execution_request_id` e o NOTE de "known issue" (`status` permanecia `pending_policy`) foi removido: agora o teste exige `approved` no broker antes da execução.
- Residual: aprovação não tem `expires_at` (campo não existe no modelo) — "decisão expirada" da INV-06 fica pendente de migration própria; consumo do pedido (`approved`→`completed` após execução) também não foi feito (aprovação é ligada ao ciclo pelo `execution_request_ids`, o que já impede replay entre ciclos).

**T133 (implementada, aguardando validação conjunta):**

- **Allowlist única de binários MCP STDIO**: `permissoes/mcp_stdio.py` com `COMANDOS_MCP_PERMITIDOS = {npx, uvx, uv, node, deno, python, python3}` (comparação por basename; caminho absoluto aceito — cobre `sys.executable` dos testes e venvs). Regras fail-closed: `command` string não vazia, token único (sem espaços), sem byte nulo, sem segmento `..`; `args` precisa ser lista/tupla de strings sem byte nulo. Um único módulo é usado por `mcp_hub` e `ferramentas` (nada de allowlist duplicada por bridge).
- **Choke points de spawn**: `_parametros_stdio` dos dois bridges ativos (`mcp_hub/services/bridge.py`, `ferramentas/bridge_mcp.py`) e dos clones legados (`mcp_hub/services/connector.py`, `ferramentas/mcp.py`) chamam `validar_comando_stdio` + passam `env=` explícito; feedback cedo em `McpForm.clean()` (erro de campo) e em `mcp_testar_preview` (400 **antes** de qualquer spawn).
- **Ambiente isolado**: `env_mcp_isolado()` monta o ambiente do filho por allowlist de chaves (`CHAVES_ENV_MCP` = superset do default do SDK `mcp` + locale/TMP/venv/CADEs) — `DJANGO_SECRET_KEY`, `DATABASE_URL`, chaves LLM/vault/BYOK nunca alcançam o processo MCP. O SDK já não herda o env completo (`get_default_environment`), mas o `env=` explícito torna o contrato determinístico e testável na nossa camada, independente de upgrade do SDK.
- **Auditoria**: toda negação vira `SecurityEvent(event_type="comando_negado", severity="HIGH")` + `logger.warning`; a gravação é best-effort (`try/except` com `logger.exception`) — o `raise` acontece mesmo com o banco indisponível.
- Testes: novo `mcp_hub/tests/test_seguranca_stdio.py` (35 casos: allowlist, bloqueios+SecurityEvent, comando/args inválidos, isolamento de env nos dois bridges, form e preview). Existentes (`test_bridge_mcp`, presets, views) usam `npx`/`uvx`/`sys.executable` → continuam dentro da allowlist.
- Residual: caminho absoluto aceito se o basename estiver na allowlist (plantar binário homônimo exige write em FS **e** write no banco — endurecer para prefixos de sistema num próximo passo); presets e conexões salvas são validados no spawn (o form/preview só dão feedback cedo).

**T134 (implementada, aguardando validação conjunta):**

- **Três camadas num único módulo** (`permissoes/filtro_saida.py` — um registry por conceito): (1) allowlist de domínios (`FiltroDeSaida`, existente), (2) anti-SSRF `validar_egress` — esquema http/https, host presente, sem credenciais na URL, hostnames de metadata (`metadata.google.internal`, `instance-data`) bloqueados pré-DNS, literais e IPs resolvidos classificados (`_motivo_ip`: link-local/metadata e multicast/indefinido **sempre** bloqueados; loopback/privados condicionados ao modo; reservados/não-global bloqueados no modo estrito), (3) transporte `requisicao_egress` — segue redirect manualmente (max 5) **revalidando cada hop** (301/302/303 degradam para GET sem corpo; 307/308 preservam método), `follow_redirects` é ignorado de propósito.
- **Política por superfície (decisão registrada)**: REST (`rest_bridge`, `tool_rest_testar`), web (`web_skill`) e MCP remoto SSE/HTTP (ambos os bridges) usam modo **estrito** (só público — INV-07). A2A (`delegar_tarefa`, `a2a_testar`, `a2a_importar`) usa `permitir_rede_local=True`: a topologia do produto é LAN/loopback (fixtures e cards locais usam `localhost`), mas metadata/link-local continua bloqueado **sempre** — `169.254.169.254` morre em qualquer superfície.
- **DNS fail-closed e testável**: literais passam direto (sem DNS); hostnames usam `socket.getaddrinfo` com injecção `resolver=` nos testes; falha de resolução, lista vazia ou IP inválido bloqueiam; **qualquer** IP não permitido do host já bloqueia (defesa contra rebinding no momento da validação).
- **Auditoria**: toda negação vira `SecurityEvent(event_type="egress_negado", severity="HIGH")` best-effort (mesmo padrão da T133: bloqueio acontece com o banco fora, falha só logada).
- **Call sites alterados**: `ferramentas/rest_bridge.py` (403 no retorno da tool), `interface_no_code/views_tools.py::tool_rest_testar` (403 JSON), `a2a_hub/services/bridge.py`, `a2a_hub/views.py` (testar/importar), `_com_sessao` de `mcp_hub/services/bridge.py` e `ferramentas/bridge_mcp.py`, `web_skill` em `ferramentas/tools_builtin.py` **e** `ferramentas/builtins/web_skill.py` (cópias mantidas em sincronia).
- **Achado corrigido no caminho**: `web_skill(url, ctx=None)` quebrava com `AttributeError` (`ctx.get` em `None`) — agora `(ctx or {})`; `session_id` vazio vira `None` (antes `SecurityEvent(session_id="")` explodiria na gravação).
- Testes: `permissoes/tests/test_filtro_egress.py` (17 funções / 38 casos: esquema, host, credenciais, metadata pré-DNS, loopback/privados estrito vs. LAN, DNS injetado, allowlist de domínios, SecurityEvent, redirects revalidados/loop/303/follow_removido), `a2a_hub/tests/test_egress.py` (2: bloqueio de metadata na delegação; LAN liberada), `ferramentas/tests/test_rest_egress.py` (5: REST 403 metadata/loopback/privado; web_skill sem DNS; `ctx=None`).
- Residual: TOCTOU entre validação DNS e conexão (rebinding exige resolver pinado num próximo passo); salvamento de `RestToolConfig` com URL interna não é validado no form (bloqueia no runtime e no "Testar" — feedback cedo fica para T1xx); MCP remoto em rede interna bloqueado (usar STDIO); egress de LLM/RAG (`billing_byok`, `rag/embeddings`) ficou fora do alvo desta ação (hosts fixos de provedor, baixo risco) — candear para INV-07 completo; escape hatch futuro (`EGRESS_ALLOW_PRIVATE_SERVICES` por tenant) para REST interno legítimo.

**T135 (implementada, aguardando validação conjunta):**

- **Helper único de caminho** (`ferramentas/caminhos.py` — um mecanismo por conceito): `raiz_sandbox(tenant, department)` → `data/sandbox/<tenant>/<department>/`; `resolver_caminho(caminho, ctx)` ancora relativos na raiz, aceita absoluto só dentro dela, `resolve()` p/ symlinks, cria os pais (tools de escrita exigem diretório) e bloqueia vazio/traversal/absoluto alheio com `SecurityEvent(event_type="path_traversal", severity="HIGH")` best-effort + `logger.warning` (mesmo padrão T133/T134).
- **Decorator `com_caminhos(*nomes)`** aplicado ABAIXO de `@registrar_tool` nas **14 tools de arquivo** de `ferramentas/tools_nativos.py` (`ler_*`, `gerar_*`, `converter_csv_excel`, `criar_grafico`, `criar_pptx`, `comprimir_pdf`, `juntar_pdfs`, `dividir_pdf`): lista resolvida item a item, padrão resolvido via `apply_defaults` (ex.: `grafico.png`), bloqueio vira `{"erro": ...}` **sem invocar** a função. `dividir_pdf` deriva a saída do caminho já resolvido (continua dentro da raiz).
- **`file_skill_office` no helper único**: remove `_sandbox_raiz` + `Path` órfãos; corrige dois achados — `ctx=None` quebrava com `AttributeError` (agora `(ctx or {})`) e o check `startswith(str(raiz))` aceitava prefixo falso (`.../sandbox1` passa em `.../sandbox` — agora `is_relative_to`).
- **DuckDB por tenant**: `conexao(tenant_id)` é lazy singleton **por tenant** (com `threading.Lock`); `listar_tabelas`/`registrar_arquivo`/`executar_sql` recebem `tenant_id`; `analise_sql` deriva o tenant do `ctx` — tabelas de um tenant nunca aparecem para outro (INV multi-tenant).
- **Injeção SQL fechada em `registrar_arquivo`**: `nome_tabela` precisa ser identificador `[A-Za-z_][A-Za-z0-9_]*` (ValueError caso contrário) e o caminho de arquivo é escapado (`'` → `''`) antes de virar SQL.
- `test_toolbus::test_analise_sql_executa_consulta_real` passou a registrar com o `tenant_id` do contexto (contrato atualizado com a mudança de conexão).
- Testes: novo `ferramentas/tests/test_caminhos_tenant.py` (20 funções: raiz por escopo, traversal/absoluto/vazio/symlink, decorator com lista/padrão/bloqueio sem executar/`ctx=None`, `file_skill_office`, isolamento DuckDB entre tenants, identificador e escape de caminho, `analise_sql` por ctx, tools nativas pelo decorator).
- Residual: cópias mortas `ferramentas/nativos/tier1-3/` e `ferramentas/builtins/file_skill_office.py` seguem sem escopo (fora do import ativo — dívida T130); `plugin/.../ingestir_dados.py` usa `duckdb.connect()` próprio por chamada (sem estado compartilhado); uploads de views usam `tempfile` e vão direto ao RAG (não passam pelas tools — sem leitura via sandbox); conexões DuckDB crescem sob demanda por tenant (limitar/TTL futuro); `InterceptadorDePermissoes.validar_caminho` (raiz `/sandbox` do container) segue órfão até a T136.

**T136 (implementada, aguardando validação conjunta):**

- **Gateway único** (`permissoes/sandbox.py` — um módulo por conceito): `Sandbox.executar_codigo` entrou na interface; `SandboxDocker.executar_codigo` roda o código em contêiner efêmero `--rm --network none --memory 256m --cpus 0.5` com o script montado (`_montar_script`, movido do plugin; dependências validadas como token pip e interpoladas com `repr` — fecha injeção na geração do script). **`_executar_local` (fallback no processo principal) foi removido**: sem Docker a chamada levanta `SandboxIndisponivel` (fail-closed); provedor desconhecido em `obter_sandbox` também falha fechado (antes caía no Docker silenciosamente).
- **DI testável + imagem honesta**: `SandboxDocker(runner=...)` injeta o executor de subprocessos (padrão `subprocess.run`) — testes rodam sem Docker; `settings.SANDBOX_IMAGEM` (default `python:3.11-slim`) substitui `IMAGEM_BASE = "harness-pme-sandbox:latest"`, que apontava para uma imagem inexistente (nenhum Dockerfile no repo); `provisionar` ganhou `sleep infinity` (a imagem default sairia na hora, quebrando `docker exec`).
- **T136 ↔ T135**: `executar_codigo(..., workspace=)` monta a raiz do tenant/department em `/sandbox` no contêiner; o gateway valida host-side que o workspace está sob `data/sandbox` (`PermissaoNegada` fora da raiz); a tool do plugin deriva o workspace do `ctx` via `ferramentas.caminhos.raiz_sandbox` (direção plugin → ferramentas, sem ciclo).
- **`validar_caminho` órfão ligado** (promessa da T135): `SandboxDocker.run_command` valida cada token de caminho absoluto (`/...`) contra `RAIZ_SANDBOX=/sandbox` além da allowlist de comando — `python /etc/passwd` morre; `python /sandbox/x.py` passa. Auditoria do interceptador (`comando_negado`/`path_traversal`) virou best-effort (mesmo padrão T133–T135; antes, banco fora virava `DatabaseError` no lugar de `PermissaoNegada`).
- **Tool `executar_codigo_sandbox`**: virou casca de delegação — sem `subprocess`/`tempfile` próprios; `SandboxIndisponivel` → `{"sucesso": False, "provider": "nenhum", "erro": ...}` com log; `provider` reportado em todo retorno (`docker`/`nenhum`).
- **Ciclo de vida**: task `permissoes.tasks.limpar_sandboxes_orfas` (beat a cada 600s) destrói `SandboxInstance` provisionadas >60min — fecha a promessa da docstring ("job de limpeza"); provedor indisponível pula com log, sem derrubar o beat.
- Testes: `permissoes/tests/test_sandbox_runtime.py` (12 funções: isolamento por argv, deps, fail-closed sem Docker, timeout, workspace montado/bloqueado, allowlist/caminhos, provedor, `_montar_script`, provisionar/destruir com DB, task) e `plugin/nativos/data_scientist/tests/test_executar_codigo_sandbox.py` (3: delegação, provedor indisponível, workspace do ctx).
- Residual: `calcular` usa `eval` restrito em processo (regex + builtins vazios — fora do critério "execuções externas", dívida declarada); MCP STDIO segue como spawn de servidor (gated pela T133, não é execução de código de usuário); `pip install` dentro do script depende de rede (contêiner sem rede falha o pip e continua só com stdlib) — imagem própria com libs pré-instaladas vira follow-up; E2B/Daytona seguem TODO.

**T102 (implementada, aguardando validação conjunta):**

- Nova seção **`3.2 Baseline reproduzível do ambiente`** no próprio plano (alvo da ação): fonte da verdade por item — Python `>=3.13`, `uv` + `uv.lock` congelado (`uv sync --frozen --group dev`), ruff (`select` crítico, `line-length=100`), pytest (`--reuse-db`, settings `dev`), dois perfis de banco (`DATABASE_URL` SQLite default vs. compose `pgvector/pgvector:pg16`), camada vetorial por `POSTGRES_*` (`rag/base_vetorial_pgvector.py:31`), Redis/eager no dev, RAG opcional (Chroma + Neo4j 5.26), flags de observabilidade desligadas, `.env.example` com placeholders e o pipeline de CI — mais o passo a passo "do zero" em 6 comandos.
- **Achado registrado**: o CI sobe Postgres e define `POSTGRES_*`, mas o Django só lê `DATABASE_URL` — o ORM em CI roda em SQLite e o serviço Postgres existe para a camada vetorial. O baseline documenta os dois caminhos em vez de esconder a divergência (convergência pertence à T103/T141).
- Baseline de testes registrado como **pendência explícita** (rodada única final, §11) — Gate 0 parcial: lock e chaves ok; "instala do zero" e "baseline de testes" só se confirmam na rodada final; ausência de resultado não é aprovação implícita (§9).
- Residual: T103 (claims de README/AGENTS) e T104 (seeds sem credenciais) seguem abertos; `uv sync` **não** foi executado nesta ação para não repontar o `.venv` em uso (o CI prova o caminho do lock).

**T103 (implementada, aguardando validação conjunta):**

- **Versão**: `pyproject.toml` `0.1.0` → `0.2.0` — única divergência real entre os três arquivos-alvo (banner do README e o histórico de `docs/distribuicao.md` já tratavam `v0.2.0` como atual; `harness_min_version: "0.1.0"` do plugin é mínimo compatível, não versão atual — mantido; nada consome a versão do metadata em runtime, `package = false`).
- **Apps**: README ganhou `agent_designer/` na árvore (presente em `INSTALLED_APPS` e na lista do AGENTS, faltava na árvore) e o comentário do `docker-compose.yml` passou a descrever os serviços reais (Postgres, Redis, Neo4j, Phoenix, Celery); claim "16 apps" → **18** (confere com `INSTALLED_APPS` first-party, lista do AGENTS — que já listava os 18 — e a árvore do README).
- **Testes**: "174+ testes" → **680+** (contagem estática: 687 funções `def test_*` em 78 arquivos, fora `.venv`; execução segue adiada à rodada única final, §11).
- **Feature ativa**: README "Feature 007 em progresso" → **"Feature 008 em andamento"**; header do AGENTS.md "Fase 8 em andamento" → **"003 em standby (ações em aberto) · feature ativa: 008-alta-coesao-baixo-acoplamento"** (003: 60 ações `[X]` / 31 `[ ]`, sem commits recentes; todo trabalho recente é `fix(008)`).
- **Provedores**: verdade = **17** (`PROVEDORES_BYOK` 16 ∪ `PROVEDORES_PLATAFORMA` 3, com 2 sobrepostos) — README já estava certo; AGENTS lista "(13)" → "(17)"; a linha histórica "7.1 ... 13 providers" é registro de fase e foi mantida.
- Residual: contagens numéricas (testes, presets, migrations limpas) re-verificáveis por comando na rodada final; a contagem de presets (42) não diverge entre os arquivos, mas não foi auditada estaticamente; claims do AGENTS sobre `makemigrations --check` dependem do gate final.

**T104 (implementada, aguardando validação conjunta):**

- **Guarda de produção** (`seed_demo`): recusa com `CommandError` quando `DEBUG=False` (`settings/dev.py` força `True`; `prod.py` fixa `False`) — a credencial documentada `demo/admin123` nunca é criada fora de dev/CI. Smoke offline sem DB: guard disparou antes de qualquer query (`GUARD_DEBUG_OK`).
- **Guarda de estado alheio**: se o tenant "Empresa Demo" já existir com funcionários ≠ `demo`, o seed aborta **antes de qualquer escrita** — não cria departamento, usuário ou dados dentro de um tenant de terceiros (critério do Gate 0). Re-execução própria (só `demo`) segue idempotente.
- **Auditoria de credenciais nos seeds**: varredura dos 5 comandos de seed (`seed_demo`, `seed_mcp_presets` — shim do `ferramentas` delega ao canônico do `mcp_hub`, `seed_system_skills`, `seed_plugin_presets`) — nenhum token/chave real (apenas label placeholder `xoxb-...`); `billing_byok` não tem seed próprio: `BillingPlan`/`TenantByokConfig` nascem no `seed_demo` com **apenas plano + orçamento** (chaves ficam só em `*_vault_ref` vazios); migrations `RunPython` sem dados de credencial.
- **Side-fix `.env.example`**: `DJANGO_DEBUG`/`DJANGO_ALLOWED_HOSTS` eram chaves mortas (settings leem `DEBUG`/`ALLOWED_HOSTS`, `base.py:51-59`, com defaults em schema) — `cp .env.example .env` não tinha efeito para elas; renomeadas para as chaves lidas.
- **Teste**: `interface_no_code/tests/test_seed_demo.py` — 3 casos (guard de produção sem gravação, aborto em tenant alheio sem escrita, idempotência + ausência de segredos BYOK), TRACE `sha256:14d0eb68`; execução adiada à rodada única final.
- Residual: `mcp_hub/seed_mcp_presets` resolve "Empresa Demo" via `.get(name=)` — com homônimos levanta `MultipleObjectsReturned`, e um tenant homônimo real receberia pre-install de presets (adotar estado alheio); não é alvo declarado desta ação → mover para a guarda única de **T180** (seeds/onboarding); tenant homônimo **sem funcionários** ainda é adotado pelo `seed_demo` (benigno, vazio); senha `admin123` mantida por convenção documentada (AGENTS/README), agora protegida pelo guard.

**T137 (implementada, aguardando validação conjunta):**

- **Achado raiz**: a rota vault do A2A nunca funcionou — `a2a_hub/views.py` chamava `salvar_credencial(chave=..., valor=...)`, mas a assinatura é `salvar_credencial(tenant_id, preset_nome, campo_nome, valor)` → `TypeError` em toda submissão com chave; o bridge lia `auth_config["key"]` do JSONField. Resultado: toda chave de agente A2A ia ao **banco em texto plano** pelo textarea "Config de Auth". Colateral: a chave era gravada com `chave=f"a2a_{card.id or 'new'}"` — todos os cards novos compartilhariam `a2a_new`.
- **Bridge** (`a2a_hub/services/bridge.py`): novo `_auth_headers(card)` — resolve `auth_config["vault_ref"]` via `credential_service.obter_credencial` (o mesmo serviço único usado pelo MCP); `VaultRefInvalida`/`OSError` → log + header vazio (**fail-closed**); caminho plaintext `auth_config["key"]` **removido**; `auth_type=none` → `{}`.
- **Form** (`A2aAgentCardForm.clean_auth_config`): rejeita JSON com campo `key`, apontando para o campo "Chave de API" (Vault); `Meta.widgets` restaurado dentro de `Meta` (bloco realocado durante a edição).
- **View**: salva o card **antes** da chave (pk estável — fecha o colisor `a2a_new`), usa os kwargs corretos (`preset_nome=f"a2a_{pk}"`), `pop("key")` defensivo e `VaultIndisponivel`/`OSError` → `messages.error` sem derrubar o save (ref anterior preservada).
- **Migração de dados** `a2a_hub/0002_migrar_auth_config_key_para_vault`: move todos os `auth_config["key"]` legados para o Vault e remove o campo; falha do Vault **aborta** a migração (plaintext não sobrevive à ação); reversão best-effort Vault→plaintext com log em ref indisponível.
- **Testes**: `a2a_hub/tests/test_auth_credenciais.py` — 7 funções (TRACE `sha256:f1f1aaac`): headers api_key/bearer via vault, fail-closed (sem ref, ref inválida, plaintext legado, auth none), rejeição no form e view grava vault sem plaintext; execução adiada à rodada única final.
- **Varredura restante limpa**: MCP (`config_valores` declara não-secretos + headers via `credential_service`), presets MCP (`api_key_env_var` guarda nome de variável, não valor), `A2aConnector.api_key_vault_ref`, plugins (apenas labels `xoxb-...`), RAG (embeddings locais; Neo4j via env) — sem segredos plaintext em py/json/yml.
- Residual: `POSTGRES_PASSWORD` default `"harness"` em `rag/base_vetorial_pgvector.py:35` (fallback dev embutido — endurecer exigência em produção = **T176**); `custom_headers` do usuário em MCP (entrada livre do usuário, fora do critério de segredo do repositório); VaultMock gera arquivo novo por uuid ao salvar (refs órfãs ao rotacionar — padrão pré-existente do MCP); dependência `a2a_hub → mcp_hub.services.credentials` é reuso do serviço único de credenciais (novo conceito paralelo seria pior).

**T138 (implementada, aguardando validação conjunta):**

- **Decisão**: declarar o stub (não implementar) — o produto não tem canal de comunicação (e-mail/Slack/etc.); inventar uma integração seria escopo novo com estado externo, contrário à linha fixada nas seeds (T104).
- `ferramentas/tools_builtin.py`: descrição da tool agora começa com **"STUB declarado (T138) ... NÃO envia"** (antes: "Envia comunicados e mensagens internos" — exatamente a ação apresentada como executada que o critério proíbe); retorno troca `status: preparado_para_envio` → **`stub_nao_implementado`** e ganha `enviado: False` + `aviso` explícito (todas as chaves originais preservadas); docstring Google style declarando o stub; `requer_aprovacao=True` e registro intactos (gate T132 não muda).
- `preparado_para_envio` não tinha consumidor (grep py/html/js/md) — mudança sem quebra; o clone morto `ferramentas/builtins/comm_skill.py` mantém o status antigo (fora do import — dívida T130).
- **Teste**: `ferramentas/tests/test_comm_skill.py` — 2 funções (TRACE `sha256:4538a0d0`) travando a declaração honesta (`enviado`, `status`, `aviso`, descrição `STUB`, `risco == "alto"`); smoke offline `SMOKE_T138_OK`; execução adiada à rodada única final.
- Residual: implementação real de comunicados vira feature nova (canal + modelo de entrega + auditoria de envio); W-03 do 003 (nome/contrato da tool) segue atendido — nome e chaves preservados.

**T140 (implementada, aguardando validação conjunta):**

- `harness_base_pme/settings/base.py`: novo `RAG_HABILITADO = env.bool("RAG_HABILITADO", default=False)` — **opt-in explícito** (antes o RAG rodava sempre que o template tinha `rag_camadas`); comentário documenta a semântica. `.env.example` ganha `RAG_HABILITADO=False` na seção do RAG.
- `agente_runtime/grafo/react_loop_helpers.py::_recuperar_rag_se_aplicavel`: sem `RAG_HABILITADO` retorna `("", {"estado": "desligado", ...})` **sem consultar** o serviço; sucesso ganha `estado: "ok"`; exceção agora devolve `("", {"estado": "indisponivel", "erro": ...})` em vez de `("", None)` (falha deixava de aparecer no trace). Agente sem `rag_camadas` continua `( "", None )` — RAG não é aplicável, não é indisponível.
- `agente_runtime/grafo/runtime_react.py::_estado_inicial`: step `rag` do `live_status` mensagens por estado — **"RAG desligado (habilitar com RAG_HABILITADO=True)"**, **"RAG indisponivel: \<erro\>"**, "Recuperou contexto RAG (N chars)" ou "RAG sem contexto relevante"; `result` agora pode ser `desligado`/`indisponivel` (antes: só `ok`/`vazio`, e falha não gerava step). O chat exibe o step na sanfona — critério "Chat informa RAG desligado ou indisponível" atendido pelo trace.
- **Teste**: `agente_runtime/tests/test_rag_optin.py` — 4 funções (TRACE `sha256:9c75b9a1`): sem `rag_camadas` → `None`; desligado → estado `desligado` **sem chamar o serviço** (monkeypatch que falharia); habilitado → contexto prefixado `## Base de Conhecimento` com `estado: ok`; indisponível → `estado: indisponivel` com `erro` preservado. Smoke offline `SMOKE_T140_OK`.
- Residual: verificação de saúde profunda (ping em Neo4j/pgvector antes do turno) fica para T144+ (healthcheck de serviço) — aqui a indisponibilidade é detectada de forma lazy no primeiro uso, que é o que o trace do chat precisa.

**T141 (implementada, aguardando validação conjunta):**

- `rag/base_vetorial_pgvector.py` (reescrita da camada de conexão/schema):
  - **Pacote**: DSN agora é montado com `psycopg.conninfo.make_conninfo` (escapa senha/especiais — a f-string anterior quebrava com `@`/`:` na senha); docstring documenta os pacotes requeridos (`psycopg[binary]>=3.2`, `pgvector>=0.5` — ambos já eram dependência principal, sem mudança de lockfile).
  - **Conexão**: `_parametros_conexao()` com prioridade **`POSTGRES_*` explícitas > `DATABASE_URL` (se postgres) > defaults do Docker Compose** (antes: só `POSTGRES_*`, ignorando `DATABASE_URL` — app que configurasse só a URL principal não encontrava o Postgres do RAG); `_get_pg_connection` com `threading.Lock` (fecha corrida de duas threads criando conexões), ping `SELECT 1` e reconexão automática (ambiente limpo sobe o app antes do Postgres e a conexão morta ficava presa no global para sempre); `_fechar_conexao()` fecha o socket órfão; duplicações `with _get_pg_connection().cursor()` (variável `conn` morta) corrigidas para reusar a mesma conexão.
  - **Schema**: `_ensure_initialized()` executa o DDL (extensão `vector`, tabela, 5 índices) **uma vez por processo** com lock — antes reexecutava `CREATE EXTENSION/TABLE/INDEX` a cada query; falha do DDL mantém a flag pendente (retry automático quando o Postgres subir) e vira `BackendVetorialFalhou` clara.
  - **Erro**: nova `rag.erros.BackendVetorialFalhou(RagErro)` — mensagem pt-BR **sem senha** (varredura de credencial no teste); conecta falha de conexão e de schema num tipo único coerente com a hierarquia `RagErro`.
- **Teste**: `rag/tests/test_pgvector_conexao.py` — 7 funções (TRACE `sha256:a7e3d1c4`), 100% offline (monkeypatch de `psycopg.connect`/`_ensure_table`): prioridade POSTGRES_* > DATABASE_URL > defaults, fallback `DATABASE_URL` percent-decodificado, escaping de senha via `conninfo_to_dict`, DDL uma vez por processo, retry após falha, erro `BackendVetorialFalhou` sem senha; smoke offline `SMOKE_T141_OK`.
- Residual: testes de integração reais com Postgres (`rag/tests/test_pgvector_backend.py` — 6 casos, exigem `docker compose up -d postgres`) seguem adiados à rodada única final; `chromadb` segue no `pyproject` (backend ativo é pgvector; `rag/base_vetorial.py` só é usado pelo teste legado de isolamento — poda de pacote/duplicação é dívida da T130/T180).

**T142 (implementada, aguardando validação conjunta):**

- **Problemas achados**: (a) `pipeline.py` gerava os vetores **com o modelo do tenant** mas os descartava — `inserir_chunks` regerava cada chunk **sem tenant** (modelo global); (b) queries (`consultar_vetores`/`consultar_vetores_escopos`) geravam o embedding da consulta sem tenant (busca com modelo ≠ indexação); (c) `rag/config.py` tinha `DIMENSAO_EMBEDDINGS = 384` morto e errado (índice é `vector(1024)`); (d) nenhum ponto validava dimensão — google (768) e huggingface (384) quebravam com o erro críptico do pgvector; (e) `TenantRagConfig` não tinha `clean()` e a view aceitava string arbitrária de modelo.
- `rag/config.py`: `DIMENSAO_EMBEDDINGS` (morto, 384) → **`DIMENSAO_VETORIAL = 1024`** — fonte única da dimensão do índice.
- `rag/embeddings.py`: **`DIMENSOES_MODELOS`** (todo choice com dimensão real: e5/openai/voyage/cohere = 1024; google = 768; huggingface = 384) + **`erro_dimensao_modelo()`** (validação única reusada por view e `clean()` — um registry, dois portões) + **`_validar_dimensao()`** guardando `gerar_embeddings` (rota API e local) → erro novo **`DimensaoEmbeddingIncompativel`** (pt-BR, acionável) antes do INSERT; chamada OpenAI ganha **`dimensions: 1024`** (trunca o 3072 nativo do `text-embedding-3-large`).
- `rag/base_vetorial_pgvector.py`: `_tenant_por_id()`; `inserir_chunks(..., tenant=None)` usa `chunk["vetor"]` pronto (lote do pipeline, sem gerar 2x — antes o lote era calculado e jogado fora) com fallback `gerar_embedding(..., tenant=)`; as duas queries agora embutem a consulta **com o modelo do tenant** (`tenant=_tenant_por_id(tenant_id)`).
- `rag/pipeline.py`: `vetor` entra no dict do chunk (lote do pipeline finalmente usado) e `inserir_chunks(..., tenant=tenant)`; mapeamento de erro no `except` simplificado para `isinstance(exc, RagErro)` (mensagens pt-BR prontas, incl. dimensão).
- `rag/models.py::TenantRagConfig.clean()`: rejeita modelo desconhecido/dimensionaismente incompatível via `erro_dimensao_modelo` (ValidationError em `modelo_embeddings`). `interface_no_code/views_config.py::configuracoes_rag`: mesma validação com `messages.error` antes de gravar (a view não usa form).
- **Teste**: `rag/tests/test_dimensao_modelo.py` — 9 funções (TRACE `sha256:b2f8e6d1`), offline: choices ≡ mapa de dimensões, default casa 1024, aceita/rejeita (google 768, huggingface 384, desconhecido), `clean()` rejeita/aceita, guarda de runtime com modelo falso 768 (levanta) e 1024 (passa); smoke `SMOKE_T142_OK`.
- Residual: modelos `api_google`/`api_huggingface` ficam **bloqueados na configuração** (dimensão fixa incompatível com o índice único) — para habilitá-los seria necessário índice por dimensão (escopo futuro); `api_anthropic`/`api_cohere` passam na dimensão mas o proxy de API ainda não implementa os provedores (erro honesto "ainda nao implementado" no runtime — alinhado à honestidade da T138); validação da view via teste de client adiada à rodada final.

**T143 (implementada, aguardando validação conjunta) — P0:**

- **Problemas achados**: (a) cache com globais `_MODELO_ATUAL`/`_E5_ATUAL` de slot único — duas PMEs com modelos diferentes se contaminavam (o prefixo e5 da A podia ser aplicado ao texto da B; thrash de recarga) e **adaptador de API com a chave do tenant era cacheado por nome** (PME B recebia a credencial da PME A); (b) filtros SQL do pgvector interpolavam valores na string (`escopo = '{tipo}'`) — aspas em valor chegariam cruas ao SQL (superfície de injeção cross-tenant num banco compartilhado).
- `rag/embeddings.py`:
  - **`_carregar_modelo(tenant)`** substitui `_obter_modelo`: modelos locais cacheados **por nome** (puros/sem estado, seguros entre tenants); **modelos de API nunca entram no cache** — adaptador novo por chamada com a chave do próprio tenant (fecha o vazamento de credencial).
  - **`_preparar(texto, *, consulta, e5)`** virou função **pura** (prefixo vem do parâmetro, não de global); `gerar_embeddings` resolve o nome do modelo da chamada e decide o e5 localmente; globais mortos `_E5_CACHE`/`_MODELO_ATUAL`/`_E5_ATUAL` removidos; `_e5(nome)` helper único; `invalidar_cache` mantém assinatura (limpa cache local — documentado que é por nome, sem estado); `_resolver_modelo` deixou de engolir exceção silenciosa (`logger.warning` + `exc_info`).
- `rag/base_vetorial_pgvector.py`: `_condicao_escopo`/`_filtro_escopo`/`_filtro_escopos` agora retornam **`(clausula, params)`** com placeholders `%s`; allowlist `_COLUNAS_FILTRO = {department_id, agent_template_id}` (coluna fora → `ValueError`); call sites (`consultar_vetores_escopos`, `apagar_por_escopo`) e `rag/amostragem.py` passam `params` no `cur.execute`. Valor malicioso vira parâmetro (não quebra a cláusula, casa com nada). `tenant_id` obrigatório em toda linha — isolamento estrutural, não só por filtro.
- `rag/base_vetorial.py` (Chroma, legado só de testes): `where` já é dict passado à API do Chroma — sem interpolação; não tocado (residual de poda T130/T180).
- **Testes**: `rag/tests/test_isolamento_tenant.py` — 7 funções (TRACE `sha256:b8c4f2a7`): **4 offline** (API não cacheia chave entre tenants; local cacheado por nome/sem estado; `_preparar` puro; filtros parametrizados + injeção neutralizada + allowlist) e **2 `django_db` "duas PMEs"** (critério): indexar/buscar em `tenant_a` nunca vê `tenant_b` (e vice-versa, `res[0]` = próprio chunk) e `apagar_por_escopo` de uma PME não remove a da outra — vetores dublê determinísticos de 1024 dims (sem download de modelo); smoke offline `SMOKE T143 OK`.
- Residual: testes `django_db` exigem Postgres (rodada final/CI, `POSTGRES_*` já no workflow); cache de resultados de query (se algum dia existir) terá de ser chaveado por tenant — hoje não há cache de resultados, só de modelo.

**T144 (implementada, aguardando validação conjunta):**

- **Problema achado**: a API de upload do wizard (`upload_conhecimento`) criava `RagDocumento(status="PENDING")` **sem salvar o arquivo nem chamar o pipeline** — todo documento submetido pela UI ficava PENDING para sempre (nunca chegava a INDEXED nem FAILED); o JS do wizard só verificava `data.id` (sucesso aparente para qualquer status).
- `interface_no_code/views/conhecimento.py::upload_conhecimento` (reescrita): valida escopo/departamento/agente **escopados no tenant** (depto alheio → 400; escopo `empresa` ancora num department do próprio tenant), grava o upload em `tempfile`, chama `indexar_documento` (registro nasce dentro do pipeline) e responde contrato terminal `{id, document_name, status, chunk_total|error}`; exceção **antes do create** → 400 com log (`logger.exception`); `finally` remove o temp file.
- `rag/pipeline.py::indexar_documento`: falha **após criar o registro** grava `FAILED` + `erro` e **retorna** o documento em vez de `raise` (docstring `Returns` atualizada — nunca retorna `PENDING`); falhas antes do `create` continuam levantando. A branch `else` de `views_conhecimento.enviar_documento` (form clássico) ficou viva e já mostra `doc.erro`.
- `interface_no_code/views/conhecimento.py::listar_conhecimento`: filtros de departamento/agente trocaram `tenant=tenant` por `department__tenant`/`agent_template__department__tenant` — docs do pipeline nascem com `tenant=NULL` e a lista não os encontrava.
- Mesma família de vazamento corrigida em dois consumidores: `interface_no_code/views_equipe.py` (mover docs entre departamentos e deletar docs de agente ao trocar de setor não viam `tenant=NULL`) e `interface_no_code/templatetags/onboarding_tags.py` (`tem_rag` agora `Q(tenant) | Q(department__tenant)`).
- `rag/tasks.py` (novo): **`marcar_pendentes_obsoletos`** (`shared_task`, default 30 min) converte `PENDING` com `created_at` antigo em `FAILED` ("Processamento interrompido… Reenvie o arquivo") — cobre processo morto no meio da indexação; beat em `settings/base.py` (600s, padrão T136).
- `wizard_novo_agente.html::enviarDocumento`: checa `status === 'INDEXED'` (fecha modal + recarrega), `FAILED` → alert com `doc.erro`, senão `data.error`.
- **Testes**: `interface_no_code/tests/test_upload_conhecimento.py` — 12 funções (TRACE `sha256:22d01284`): INDEXED com `chunk_total`; FAILED terminal com erro; erro pré-create → 400 sem registro; temp file removido; validações (sem arquivo/depto/escopo/depto alheio → 400, sem tenant → 403); listagem encontra doc `tenant=NULL` e não vê doc alheio; sweeper marca PENDING antigo e preserva PENDING recente/INDEXED; smoke offline `SMOKE T144 OK`.
- Residual: endpoint de upload usa só `@login_required` (o form clássico usa `requerir_supervisor`) — verificação de capability para API JSON fica para ação de governança própria; sem limite de tamanho de arquivo na API (pré-existente, `DocumentoForm` do form clássico valida); `interface_no_code/views.py` (arquivo morto, T130) ainda tem cópia antiga da view.

**T145 (implementada, aguardando validação conjunta):**

- **Problema achado**: `AgentTemplate.model_config` (FK "Modelo LLM" do cadastro) e `ServicoDeModelos.modelo_do_agente` existiam, mas **nunca eram usados** — `AgenteNode` chamava `runtime.model_builder(tenant_id, tools)`, ou seja, todo agente executava com o modelo padrão do tenant, ignorando o modelo selecionado no cadastro; o estado (`EstadoReact`) nem sequer carregava `agent_template_id`.
- `agente_runtime/grafo/modelo.py::construir_chat_model(tenant_id, *, tools, agent_template_id)`: nova prioridade — (1) `_modelo_do_template` lê `AgentTemplate.model_config` com filtro **defensivo** `department__tenant_id` + `model_config__tenant_id` (cross-tenant nunca resolve), usa a chave do próprio config via Vault e `_por_provedor` (mesma fábrica rica de base_url do path tenant); (2) fallback para o `RoteadorLLM` (BYOK/plataforma) como antes; chave ausente no config do agente → `RoteamentoError` (mesmo contrato do AgenteNode → `FAILED` com motivo).
- `react_loop_helpers.py::EstadoReact` + `runtime_react.py::_estado_inicial`: estado agora expõe `agent_template_id` (preenchido **em toda chamada**, sessão nova ou continuação; `state_data` antiga degrada com `.get()` → fallback tenant).
- `agente_runtime/grafo/nodes/agente_node.py`: passa `agent_template_id=estado.get(...)` ao builder; contrato de `model_builder` documentado como `(tenant_id, *, tools=None, agent_template_id=None)` — 3 fakes de teste (`test_live_status`, `test_react_loop`, `test_system_prompt`) ajustados.
- Caminhos cobertos: chat normal, executor e chat-teste do designer passam todos por `executar_sessao` → `RuntimeReact` → `AgenteNode` ✓; `RuntimeDoAgente`/`grafo/runtime.py` é legado só de testes (residual T130, não tocado); `ServicoDeModelos.modelo_do_agente` continua órfão — candidato a **fábrica única** em ação futura (não duplicar: T145 estende a fábrica já ligada ao `bind_tools`).
- **Testes**: `agente_runtime/tests/test_modelo_agente.py` — 7 funções (TRACE `sha256:59f8d034`): agente com config usa o modelo dele (captura provider/chave); sem config cai no padrão; template de outro tenant ignorado; `model_config` de outro tenant ignorado; chave ausente → `RoteamentoError`; `_estado_inicial` expõe `agent_template_id`; `AgenteNode` repassa o id ao builder (stub falha rápido, sem LLM); smoke offline `SMOKE T145 OK`.
- Residual: `temp/max_tokens/temperature` do `TenantModelConfig` não são aplicados na fábrica `_por_provedor` (fixos em temperature=0/timeout=60 — comportamento pré-existente, candidato junto com a fusão de fábricas).

**T146 (implementada, aguardando validação conjunta):**

- **Problema achado**: `RuntimeReact._registrar_uso` existia mas **nunca era chamado** — o caminho real não gravava `CustoRecurso` nem `AgentTraceEvent`, ou seja, o dashboard (`views/dashboard.py::home`) mostrava **zero** de tokens/custo para sessões do react; o método morto ainda resolvia provider/modelo pelo **tenant** (errado desde a T145) e ficaria quebrado sem `_extrair_*`.
- `agente_runtime/grafo/runtime_react.py`: morto `_registrar_uso` → **`registrar_chamada_llm(estado, resposta, duracao_ms, provider, modelo, custo, usage)`** — débito na sessão primeiro (dinheiro sobrevive), depois `SessionIO` intermediate (motivo/modelo/tokens/duração), depois `registrar_uso_llm` → `AgentTraceEvent(tipo=llm, detalhe+duracao_ms)` + `CustoRecurso(provedor, modelo, quantidade=tokens, custo)` — fontes do dashboard; tudo em `try/except logger.exception` (best-effort T133, nunca derruba a sessão); `AgentSession.DoesNotExist` → return silencioso.
- `agente_runtime/grafo/nodes/agente_node.py`: após o passo `llm` do live_status, chama `runtime.registrar_chamada_llm(...)` com os dados **reais da chamada** (response_metadata; `getattr` do método — runtimes/stubs antigos sem o método seguem funcionando; exceção → `logger.exception` e a resposta volta normal); provider/modelo com fallback: `response_metadata` → `provider_do_modelo(modelo)` / `model_name` do model instanciado → `"unknown"`.
- `agente_runtime/grafo/modelo.py::provider_do_modelo(modelo)`: infere provedor pela classe (`ChatAnthropic`/`ChatBedrock`/`AzureChatOpenAI`) e pela base URL (`_PROVEDORES_POR_TRECHO_BASE_URL` inverso do `_por_provedor` — deepseek/ollama/groq/...), desembrulhando `RunnableBinding` (`bind_tools`); sem ele pricing e agrupamento do dashboard cairiam sempre em `unknown` (o `response_metadata` das libs OpenAI/Anthropic não traz `provider`).
- Débito vs estado: `_debitar` incrementa `sessao.accumulated_cost` por chamada; `_persistir` grava o total absoluto do estado (base lida do mesmo campo em `_estado_inicial`) — convergem sem dupla contagem e a sessão interrompida/FAILED preserva o que já foi chamado.
- **Testes**: `agente_runtime/tests/test_trace_custo.py` — 12 funções (TRACE `sha256:5cd6e467`): 6 offline de `provider_do_modelo` (classes, base_url, binding, unknown); `registrar_chamada_llm` persiste evento+custo+IO+débito e ignora sessão inexistente; `AgenteNode` chama o registrador com dados reais, falha de auditoria não derruba o node e runtime legado sem o método continua funcionando; smoke offline `SMOKE T146 OK`.
- Residual: `SessionStep` (atividades recentes do dashboard) continua sendo gravado só pelo `permissoes/auditoria` (gates) — passos de LLM/tool do react aparecem via `live_status`/`trace_events` (T165 cuida da sanfona); preços continuam fallback `$3/$15` quando não há linha em `ModelPricing` (política existente).

**T147 (implementada, aguardando validação conjunta):**

- **Problema achado**: `Gatekeeper.pode_iniciar_sessao` (simplificado na T136) só verificava `tenant.is_active()` — **nunca olhava orçamento**; `TenantByokConfig.current_monthly_spend` **nunca era atualizado por ninguém** (só admin/forms/seed) → `max_monthly_budget` era decoração: gasto sempre 0, bloqueio nunca disparava.
- `billing_byok/services/orcamento.py` (novo): **fonte da verdade = soma de `CustoRecurso` do mês corrente** (janela `created_at >= dia 1` — rollover automático, sem reset manual):
  - `gasto_mensal(tenant_id)` → `Decimal` da soma;
  - `dentro_do_orcamento(tenant_id)` → sem config ou `max_monthly_budget is None` = sem limite; `gasto <= limite` = dentro (`0` bloqueia qualquer gasto > 0; "excedido" = `gasto > limite`);
  - `sincronizar_gasto_mensal(tenant_id)` → grava o espelho `current_monthly_spend` (2 casas, só quando muda).
- `billing_byok/services/gatekeeper.py`: `pode_iniciar_sessao` = tenant ativo **E** `dentro_do_orcamento` — bloqueio loga `orcamento mensal excedido (T147)`; o gate **relê a soma real** (não depende do espelho) → consistência garantida; `executar_sessao` já chama o gate no início (caminho existente, `finalizar_sessao(FAILED, "tenant sem plano ou orçamento")`).
- `agente_runtime/auditoria/registro.py::registrar_custo`: após criar o registro, **sincroniza o espelho** (best-effort `try/except logger.exception`) — choke point único de todo custo escrito (LLM, tools, sandbox); falha de espelho não afeta o gate (que lê a soma).
- `billing_byok/tasks.py` (novo): `sincronizar_gastos_mensais` recalcula a coluna de todos os tenants (cobertura do rollover sem chamadas no mês novo); beat `settings/base.py` diário (86400s, padrão de entries T136/T144).
- **Testes**: `billing_byok/tests/test_orcamento.py` — 15 funções (TRACE `sha256:f859e291`): soma só do mês corrente; sem config/sem limite; abaixo/igual/excedido; limite 0; espelho 2 casas + idempotente; `registrar_custo` sincroniza sozinho; gate (ativo sem config, excedido, dentro, tenant inativo, tenant inexistente); task diária sincroniza 2 tenants; smoke offline `SMOKE T147 OK`.
- Residual: forma de exibição do orçamento no form (`interface_no_code/forms.py` já expõe `max_monthly_budget`) não mudou; `ObservadorDeCusto` continua cuidando do limite **por sessão** (`budget_limit`, default $10) — níveis separados (sessão vs tenant) por desenho; custos de outros recursos (sandbox etc.) entram na mesma soma (orçamento = dinheiro, não só LLM).

**T148 (implementada, aguardando validação conjunta):**

- **Problema achado**: `agente_runtime/requisitos.py` (requirements), `AgentTemplate.output_schema` e `gates_config.max_turns`/`budget_limit` existiam mas **não rodavam no grafo real** — requirements tinha zero call sites (docstring prometia integração com `_gate()` que nunca existiu), `output_schema` só virava uma linha de prompt, `gates_config.max_turns` só era lido pelo system prompt (o grafo usava `sessao.max_turns` cru), e o orçamento da **sessão** era checado só no start da task (`ObservadorDeCusto`) — no meio do react loop um runaway de custo nunca era bloqueado.
- `agente_runtime/grafo/runtime_react.py::regras_configuradas(sessao)` (novo): lê a **forma dict** de `gates_config` (skills gravam lista de `GateEspec` — nela não há regras; guard `isinstance(dict)` impede `AttributeError`) e devolve `max_turns` efetivo (`min(sessao.max_turns, gates_config.max_turns)`), `budget_limit` (float), `regras_requisitos` (via `extrair_requisitos`), `acao_requisito` (default `avisar`) e `output_schema`; `_estado_inicial` transporta tudo no `EstadoReact` (canais novos: `budget_limit`, `regras_requisitos`, `acao_requisito`, `output_schema`) → o prompt e o grafo passam a ler **a mesma** configuração (caminho existente de `_estado_inicial`, cobre chat, agendamento e retry).
- **Anti-runaway de custo**: `AgenteNode.__call__` ganhou guarda **antes** de construir o modelo — `accumulated_cost >= budget_limit` → step `limite_orcamento` no live_status, `AIMessage` final sem `tool_calls`, `status=FAILED`, `terminal_motivo=orcamento_da_sessao_excedido` (padrão do `LimiteNode`, T127); sem `budget_limit` no estado, não bloqueia (compat com estados antigos).
- **Requirements no pós-processo**: `_persistir` chama o novo `_aplicar_regras_finais(sessao, resultado, status)` imediatamente após determinar `status_resultado` (antes do save); valida a **última resposta final** (IA com conteúdo e **sem** `tool_calls` pendentes — `RUNNING`/`FAILED` pré-existentes não validam): violações → `registrar_viacao` (contador `requirement_violations` + `AgentTraceEvent(tipo=gate, no=requirement_violation)`) + step `gate` visível; ação `bloquear`/`avisar_e_parar` → `status=FAILED` + `terminal_motivo="requisito de comportamento violado"`; demais ações → só registra (heurística não derruba chat). Fallback: se o estado não carregar as regras (checkpoint antigo), extrai do template com guard de forma dict.
- **`output_schema` validado** (observacional): `_validar_output_schema(schema, conteudo)` — remove cercas de bloco, `json.loads`, suporta JSON Schema parcial (`properties`/`required`) **e** schema flat (campo → exemplo), checagem de tipo sem engolir `bool` como `int`; violação → step `output_schema` (`result=invalido`) + `AgentTraceEvent(no=output_schema)` + `logger.warning` — **sem** FAILED (corrigeção no chat, não perde a conversa).
- Correção da mesma família: `_verificar_artifacto` agora **ignora** `gates_config` em forma lista (antes `gates.get(...)` em lista = `AttributeError` que derrubava o pós-processo inteiro — bug latente criado pelos writers de skills/seed).
- **Testes**: `agente_runtime/tests/test_regras_configuradas.py` — 27 funções (TRACE `sha256:143ccff6`): schema (JSON Schema, flat, cerca, tipo, bool≠integer, vazio); `regras_configuradas` (cap, fallback, lista, budget, schema não-dict); `_aplicar_regras_finais` (violação+contador+trace, bloquear→FAILED, conforme, fallback, output observacional, FAILED/tool_calls não validam, lista não derruba, `_verificar_artifacto` lista); guarda de orçamento do `AgenteNode` (bloqueia antes do `model_builder`, abaixo do limite segue, `None` não bloqueia); smoke offline `SMOKE T148 OK`.
- Residual: a UI de turnos ainda exibe `sessao.max_turns` (o grafo pode parar antes, pelo cap do template — só display); `registrar_viacao` mantém o nome legado (typo `viacao`) para não quebrar chamadas; ação `pedir_confirmacao`/`reformular` dos templates não é interpretada (só `bloquear`/`avisar_e_parar` encerram — as demais são registro); `LimiteEspec.max_correcoes`/`timeout_llm_s` continuam fora do escopo desta ação.

**T149 (implementada, aguardando validação conjunta):**

- **Problema achado**: a verificação de artefato **nunca rodava de verdade** — `_verificar_artifacto` lia `gates_config["verificacao"]` (forma dict), mas os writers reais (`interface_no_code/skills.py`, `skills/business.py`, `seed_demo`) gravam `gates_config` como **lista** de `GateEspec` e mandam os verificadores para `spec_json["verificadores"]` → `conf` era sempre `None`; quando existia, falha virava só `VerificationResult` no banco (**log em `logger.debug`, sem step, sem trace** — UI `agent_designer/views_auditoria` filtra `tipo__in=[..., "verificacao"]` que ninguém nunca criava); e o call acontecia **depois** do `sessao.save` de `_persistir` (qualquer mutação de `live_status` ali se perderia). `verificacao/servico.py::ServicoDeVerificacao` (service com registro + ciclos) também tinha **zero call sites**.
- `_confs_verificacao(template)` (novo, em `react_loop_helpers`): prioriza a forma legada `gates_config["verificacao"]` (testes/auditoria), senão lê `spec_json["verificadores"]` (caminho real de skills/seed — funciona inclusive com `gates_config` em lista); configs sem `tipo` são filtradas.
- `_verificar_artifacto(sessao, ultima_ai, live=None)` reescrito: delega o registro ao **`ServicoDeVerificacao`** (um serviço por conceito — `VerificationResult` gravado só lá), e em `fail` gera **três sinais visíveis**: step `verificacao` (`result=fail`, com `tipo`/`detalhes`) no `live_status` (sanfona do chat), `AgentTraceEvent(tipo=verificacao, no=<tipo>)` (visão que `views_auditoria` já consultava e nunca recebia) e `logger.warning`; exceção do verificador → `logger.exception` + `continue` (best-effort, nunca derruba a sessão).
- `_persistir` reestruturado: `_ultima_ai_final(resultado)` (novo helper — AI com conteúdo **e sem** `tool_calls`, usado também pelo `_aplicar_regras_finais` da T148) é calculado **antes** do `save` e a verificação roda ali → step de falha persiste em `state_data`; `_registrar_io(output)` pós-save reutiliza a mesma mensagem (o filtro ficou estrito: mensagens intermediárias com `tool_calls` deixam de ser tratadas como "saída").
- **Testes**: `agente_runtime/tests/test_verificacao_artefato.py` — 14 funções (TRACE `sha256:2cf9519d`): resolução de config (dict legado, spec+lista, prioridade, sem tipo); verificação (pass, fail com step+trace, desconhecido, sem config, sem resposta, `live=None`, exceção não propaga via monkeypatch); `_persistir` (fail sobe para `state_data`, pass não gera step de falha); smoke offline `SMOKE T149 OK`.
- Residual: verificador conhecido da spec mas não registrado (`schema`) → `ServicoDeVerificacao` loga warning e retorna `pass` **sem** `VerificationResult` (semantica legada do service mantida); o **loop de correção** (`ServicoDeVerificacao.gerar_feedback`/`pode_corrigir`/`registrar_correcao` + `LimiteEspec.max_correcoes`) continua sem chamador — automatizar turnos de correção é mudança de desenho do grafo, fora do critério "registrada e visível"; kit de tools `verificacao_execucao`/`llm_as_judge` (`views_equipe`) segue sem verificador registrado.

**T150 (implementada, aguardando validação conjunta):**

- **Problema achado (4 defeitos de contrato, dois deles fatais)**:
  1. **A2A**: `delegar_tarefa` devolvia só `task_id`/`status`/`duracao_ms` — o `content` real da task remota (`status.message` + `artifacts[].parts`) era **descartado**; pior, erro JSON-RPC no payload 200 virava `result={}` → "sucesso" com `status=UNKNOWN` (falha mascarada).
  2. **Multiagente via ToolBus**: o wrapper `_executar(**kwargs)` não tratava o `ctx` que `ToolBus.executar` sempre passa (`funcao(**esquema, ctx=contexto)`) — `executar_transferencia` recebia `TypeError` (kwargs obrigatórios `tenant_id`/`employee_id` não existem no esquema) e a tool **SEMPRE** retornava `{"erro": TypeError}` no caminho real.
  3. **Content sempre vazio**: `RoteadorLLM.chamar` devolve `{"content", "usage"}`, mas `executar_transferencia` lia `resposta["resposta"]` → sub-sessão e retorno ficavam **com string vazia**.
  4. **Estado/isolamento**: `AgentSession.objects.get(..., tenant_id=...)` → `FieldError` (o modelo não tem coluna `tenant`); employee buscado **sem escopo de tenant**; falha do roteador gravava só `status` na sub-sessão (o `erro` se perdia do `state_data`).
- `a2a_hub/services/bridge.py`: helpers `_textos_das_partes`/`_extrair_conteudo_a2a` (T150) + contrato novo — `resultado.content` preenchido (message + artifacts concatenados); erro JSON-RPC → `{"erro": "JSON-RPC: ..."}`; estado `failed`/`canceled` (com ou sem prefixo `TASK_STATE_`) → `erro` **e** `resultado` (content preservado — não perde a resposta nem o motivo da falha); hardening de `status` (`or {}`/`or "UNKNOWN"`).
- `ferramentas/transferencia.py`:
  - wrapper do ToolBus **derivado do `ctx`**: `tenant_id`/`department_id`/`employee_id` do contexto da sessão e `sessao_pai_id = ctx.session_id` (padrão dos builtins com `ctx: dict | None = None`);
  - content: `resposta.get("content") or resposta.get("resposta")` (chave real + compat com mocks legados);
  - escopos: pai via `agent_template__department__tenant_id`, employee via `department__tenant_id` (isolation INV-05);
  - falha: `state_data["erro"]` gravado junto do `status=FAILED` (`update_fields` inclui `state_data`); log com `%s` em vez de f-string.
- **Testes**: `a2a_hub/tests/test_contrato_delegacao.py` — 8 funções (extração message/artifacts/concat/vazio; content preservado; failed com erro+content; JSON-RPC; sem resposta) e `ferramentas/tests/test_transferencia_contrato.py` — 7 funções (invoke real do ToolBus com content; sem ctx → erro não-TypeError; chave legada `resposta`; employee de outro tenant; pai de outro tenant; resultado gravado na sub-sessão; falha do roteador preserva `erro`). TRACE `sha256:6179274a`; smoke offline `SMOKE T150 OK`.
- Residual: a transferência segue com LLM síncrono direto (`RoteadorLLM`) em vez do grafo react completo (comentário "em produção usa ReactLoop" — roteamento de sub-sessão pelo `executar_sessao` é evolução futura); sub-sessão não herda `max_turns`/`budget_limit` do pai (usa defaults do modelo); contrato de `erro` legado do ToolBus (`{"erro": ...}` sem `status`) mantido para allowlist/validação.

**T160 (implementada, aguardando validação conjunta):**

- **Problema achado**: o POST do chat (`chat_agente`) dispara `executar_sessao` sem reabrir a sessão; `_persistir` guarda `status in ("COMPLETED","FAILED")` e **descarta todo o resultado do grafo** (early return preservando o estado antigo). Fluxo quebrado: `nova_sessao` sem mensagem nasce `COMPLETED` ("digite sua mensagem abaixo") e a primeira mensagem se perdia; idem qualquer conversa seguinte após `COMPLETED`.
- `agente_runtime/services/estado_sessao.py`: novo `reabrir_para_continuacao(sessao_id)` — claim CAS `terminal -> RUNNING` + `finished_at=None` (só age em `COMPLETED`/`FAILED`; não-terminal é no-op e devolve `False`).
- `interface_no_code/views/chat.py`: `chat_agente` POST chama `reabrir_para_continuacao` antes do `transaction.on_commit(...delay)`; a guarda de imutabilidade de `_persistir` deixa de bloquear a continuação; escopo (404) inalterado.
- `interface_no_code/templates/interface_no_code/chat_agente.html`: formulário de mensagem exposto também em `COMPLETED` (bloco de input reestruturado junto com T161 — sem isso a continuação era inacessível na UI).
- **Testes**: `interface_no_code/tests/test_continuacao_sessao.py` — 8 funções (CAS completed/failed/não-terminal/pk desconhecido; view: reabre+dispatch, running não muda, POST vazio não dispatcha, 404 de escopo preservado). TRACE `sha256:9c75b9a1`.
- Residual: mensagem enviada com `WAITING_FOR_APPROVAL` segue concorrente com a aprovação pendente (comportamento pré-existente; UI de aprovação é T161); dois POSTs rápidos podem disparar duas tasks na mesma sessão (fila única do Celery mitiga; serialização por sessão é evolução futura).

**T161 (implementada, aguardando validação conjunta):**

- **Problema achado**: polling só iniciava em `RUNNING` — sessão em `WAITING_FOR_APPROVAL` nunca atualizava após decisão no Inbox; transição `RUNNING -> WAITING` não recarregava (banner de aprovação nunca aparecia); no limite de 300 polls o JS morria em silêncio (UI morta com sessão ainda ativa); a UI de input escondia o form em `COMPLETED` (continuação do T160 inacessível) e **exibia o form em `WAITING_FOR_APPROVAL`** (envio concorrente com a aprovação pendente).
- `interface_no_code/templates/interface_no_code/chat_agente.html`:
  - input reestruturado em 4 estados — `WAITING_FOR_APPROVAL` = banner + Inbox (**sem** form); `FAILED` = painel de erro + retry (sem form); `RUNNING`/`COMPLETED` = form (placeholder por estado) + linha de relatório/limpar em `COMPLETED`;
  - polling inicia em `RUNNING` **e** `WAITING_FOR_APPROVAL`; qualquer mudança de estado (`data.status !== statusAtual`) recarrega para renderizar a UI do novo estado; `maxPolls` recarrega (resync) em vez de parar.
- **Testes**: `interface_no_code/tests/test_chat_estados_ui.py` — 8 funções (UI por estado, fallback de causa de erro, polling em ambos os estados ativos, terminal estático). TRACE `sha256:9c75b9a1`.
- Residual: `maxPolls` com reload pode ciclar a cada 10min se a sessão ficar presa em `RUNNING` sem task (rede de segurança: sweeper T126/`expirar_sessoes_presas`); durante `WAITING_FOR_APPROVAL` o usuário só envia mensagem após a decisão (opção consciente — fecha o risco de execução concorrente do T160).

**T162 (implementada, aguardando validação conjunta):**

- **Problema achado**: `fetch('/chat/' + sessionId + '/ajax/')` com path absoluto — instalação servida em subpath (`FORCE_SCRIPT_NAME`/proxy) buscava a URL errada e o polling morria em 404 (silencioso, no `.catch`).
- `interface_no_code/templates/interface_no_code/chat_agente.html`: `chatAjaxUrl` derivado de `{% url 'interface_no_code:chat_status_ajax' ... %}` (com `null` quando não há sessão ativa — evita `NoReverseMatch` com uuid vazio); guarda do polling exige `chatAjaxUrl`; único `fetch` da página agora usa a variável.
- **Testes**: `interface_no_code/tests/test_polling_subpath.py` — 2 funções (URL reversa renderizada + ausência do path hardcoded; página sem sessão define `null`). TRACE `sha256:9c75b9a1`.
- Residual: nenhum outro `fetch`/path absoluto no template (grep único); demais assets (CDN highlight.js/material-icons) já são absolutos externos.

**T163 (implementada, aguardando validação conjunta):**

- **Problema achado (P0 — execução de script no navegador)**:
  1. `renderMarkdown` fazia `el.innerHTML = marked.parse(...)` **sem sanitização** — `marked` permite HTML bruto (`<script>`, `<img onerror>`, `javascript:`); resposta de LLM e conteúdo do usuário passam pelo mesmo `.chat-content`;
  2. `renderer.code` custom injetava `code` cru (o marked moderno entrega o texto sem escapar ao renderer);
  3. preview de anexo: `chip.innerHTML = ... + this.files[i].name` — nome de arquivo malicioso executa;
  4. mesmo vetor fora do chat: `wizard_novo_agente.html` interpola `doc.document_name`/`doc.id` cru no `innerHTML` da lista de documentos.
- `interface_no_code/templates/interface_no_code/chat_agente.html`: DOMPurify 3.1.7 (CDN) + `el.innerHTML = DOMPurify.sanitize(marked.parse(...))` com guarda `typeof DOMPurify !== 'undefined'` (CDN falhou → fica o texto escapado, nunca HTML cru); `escapeHtmlChat()` aplicado no `renderer.code`; preview de anexo montado com `createElement` + `createTextNode`.
- `interface_no_code/templates/interface_no_code/designer/wizard_novo_agente.html`: helper `escapeHtml()` local + escape de `doc.id`, `doc.document_name` e `doc.chunk_total` na lista de documentos.
- **Testes**: `interface_no_code/tests/test_sanitize_chat.py` — 6 funções (DOMPurify carregado e exigido na guarda, code escapado, preview sem `innerHTML` de nome, origem `textContent`, wizard do designer). TRACE `sha256:9c75b9a1`.
- Residual: sanitização é client-side por decisão (não destrói exemplos de `<script>` legítimos no conteúdo persistido — `<pre><code>` continua com o texto real); demais `innerHTML` do designer (`editar_agente.html`) usam só strings constantes (round-trip de botão).

**T164 (implementada, aguardando validação conjunta):**

- **Problema achado**: o painel `FAILED` referenciava `state_data.aprovacao.erro`, mas a view **nunca enviava `state_data` no contexto** → ramo morto, o usuário sempre via "Detalhes nao disponiveis"; e a causa real (`terminal_motivo` gravado pelo T126/finalizar_sessao) não era exibida em lugar nenhum do chat.
- `interface_no_code/views/chat.py`: contexto ganha `state_data` (`active.state_data or {}`).
- `interface_no_code/templates/interface_no_code/chat_agente.html`: ordem de exibição da causa — `terminal_motivo` (T126) → `aprovacao.erro` (legado) → fallback genérico; autoescape do Django + `truncatechars:200` (sanitizado, sem `|safe`).
- **Testes**: `interface_no_code/tests/test_erro_no_template.py` — 5 funções (motivo real, prioridade sobre aprovação, erro de aprovação sem motivo, fallback, escape de HTML na causa). TRACE `sha256:9c75b9a1`.
- Residual: `relatorio_sessao` não exibe `terminal_motivo` (só o chat); causa de exceção pode conter trecho de mensagem do provedor (truncado a 200 chars; sem stack trace persistido).

**T165 (implementada, aguardando validação conjunta):**

- **Problema achado (2 defeitos, um bloqueador)**:
  1. **Bloqueador**: `_serializar_estado` fazia `dados["messages"] = []` e depois iterava `dados.get("messages")` — a **própria lista zerada** → histórico nunca persistia (`historico` vazio, `retry_sessao` sem última mensagem, sanfona sem mensagens). Pré-existente no HEAD, sem cobertura de teste (o único teste de replay usa o `RuntimeDoAgente` legado).
  2. A sanfona lia `live_status` **global** (última execução) para **todas** as mensagens do assistente — todo bubble antigo mostrava o trace da execução mais recente.
- `agente_runtime/grafo/react_loop_helpers.py`:
  - `_serializar_estado` itera `estado.get("messages")` (histórico reconstruído) e escreve `msg_dict["trace"]` a partir de `additional_kwargs` (IA);
  - `_para_mensagem` rehidrata `trace` via `additional_kwargs` (round-trip estável entre execuções);
  - novo `_associar_trace_execucao(state_data, live_status)`: grava o `live_status` (com step de verificação do T149) **na última resposta do assistente com conteúdo**, sem steps → no-op; chamado em `_persistir` logo após a serialização.
- `interface_no_code/templates/interface_no_code/chat_agente.html`: sanfona por mensagem — `{% if msg.trace.steps %}` + loop `msg.trace.steps` (mensagens antigas sem trace não renderizam accordion; o `live_status` global sai do template).
- `interface_no_code/views/chat.py`: remove a chave de contexto `live_status` (agora morta — o ajax do endpoint continua alimentando a UI de polling).
- **Testes**: `agente_runtime/tests/test_trace_por_mensagem.py` — 10 funções (serialização completa/system/sem mensagens; marcação da resposta final, no-op sem steps, AI sem conteúdo, state sem chave; round-trip simples/com tool_calls/sem trace) e `interface_no_code/tests/test_sanfona_trace.py` — 3 funções (accordion próprio, não reutiliza live_status, duas respostas = dois accordions). TRACE `sha256:9c75b9a1`.
- Residual: mensagens persistidas antes desta ação ficam sem sanfona (trace não retroativo); um trace por resposta final (mensagens intermediárias com tool_calls não recebem trace próprio).

**T166 (implementada, aguardando validação conjunta):**

- **Problema achado**: em `interface_no_code/urls.py` o catch-all `designer/<uuid:template_id>/<str:acao>/` (`status_agente`) vinha **antes** das rotas dedicadas — `chat-teste` e `chat-teste-logs` casavam com `<str:acao>` e eram redirecionados com "Acao invalida" (rotas inalcançáveis; o teste legado passava porque aceitava `302` **ou** `405`). O mesmo shadowing existia em `agent_designer/urls.py` (`<str:acao>` antes de agendamentos/auditoria/chat-teste).
- `interface_no_code/urls.py`: rotas `chat_teste`/`chat_teste_logs` movidas para **antes** do catch-all (com comentário de ordem).
- `agent_designer/urls.py`: catch-all `status_agente` movido para o **fim** da lista (arquivo não incluído no root hoje, mas corrigido para não armadilhar quando for incluído).
- **Testes**: `interface_no_code/tests/test_rotas_chat_teste.py` — 5 funções (`resolve` → `url_name` dedicado nas duas rotas, catch-all ainda resolve `status_agente`, GET → **405 exato** das views corretas). TRACE `sha256:9c75b9a1`.
- Residual: nenhuma tela/link do repositório referencia `chat_teste` (grep em `*.html` vazio) — as rotas estão corretas mas órfãs de UI; ligar o botão de teste do designer é evolução de produto.

**T167 (implementada, aguardando validação conjunta):**

- **Problema achado**: `chat_teste_logs` fazia `sessao.steps.values("turn", "tool_name", "tool_input", "tool_output", ...)` — **esses campos não existem** em `SessionStep` (modelo real: `turn, action, tool, status, cost, created_at`) → `FieldError` capturado pelo `except` → **500 em toda chamada**, mesmo sem passos (validação de campo acontece na construção da query). Mesmo com campos corretos, `created_at` (datetime) e `cost`/`custo` (Decimal) quebrariam o `JsonResponse` puro.
- `agent_designer/views_chat_teste.py`:
  - `steps`: `values("turn", "action", "tool", "status", "cost", "created_at")`;
  - `trace`: `values("turn", "tipo", "no", "detalhe", "custo", "duracao_ms", "created_at")` (enriquecido com custo/duração);
  - resposta com `encoder=DjangoJSONEncoder` (datetime + Decimal).
- **Testes**: `interface_no_code/tests/test_chat_teste_logs.py` — 3 funções (task substituída popula `SessionStep`/`AgentTraceEvent` reais → 200 com todos os campos; sessão sem trilha → 200 listas vazias; mensagem vazia → 400). TRACE `sha256:9c75b9a1`.
- Residual: `except Exception` genérico devolve `str(e)` ao supervisor (mensagem de erro técnico; sem stack trace) — mantido por ser API interna de supervisor; task chamada síncronamente por design do chat-teste.

**T170 (implementada, aguardando validação conjunta):**

- **Problema achado**: o `Dockerfile` roda `CMD ["gunicorn", ...]` no runtime, mas `gunicorn` **não estava** em `pyproject.toml` nem em `uv.lock` → build instalava o venv sem o servidor WSGI e o container de produção morria com `exec: gunicorn: not found`. `pgvector>=0.5` já estava declarado e no lock (verificado antes de mexer).
- `pyproject.toml`: `"gunicorn>=23"` adicionado a `dependencies`; `uv add` regenerou o `uv.lock` (gunicorn 26.2.0 + 2 transitas) sem tocar nas versões dos demais pacotes.
- **Validação**: `uv lock --check` → exit 0 (lock consistente com o pyproject); `ruff check` e `git diff --check` limpos.
- Residual: `uv sync --frozen` / build da imagem ficam para a validação conjunta (CI/Docker), junto com o resto dos testes.

**T171 (implementada, aguardando validação conjunta):**

- **Problema achado**: o `HEALTHCHECK` do `Dockerfile` e o healthcheck do serviço `app` chamam `http://localhost:8000/health/`, mas **não existia rota `/health/`** em `harness_base_pme/urls.py` — a requisição caía em `"" → interface_no_code.urls` (home) e devolvia `302` para o login; o Compose marcava o container como `unhealthy` e o `depends_on: service_healthy` de outros serviços nunca era satisfeito.
- `harness_base_pme/views.py` (novo): view `health` com `require_GET` + `never_cache`, executa `SELECT 1` no banco (única dependência síncrona crítica) e responde `200 {"status":"ok","checks":{"database":"ok"}}` ou `503 {"status":"degraded",...}` **sem expor a mensagem do driver**. Broker Celery, RAG e provedores externos são degradáveis e não derrubam o healthcheck.
- `harness_base_pme/urls.py`: rota `path("health/", health, name="health")` registrada antes dos `include()`; o `TenantGatekeeperMiddleware` só resolve `request.tenant` (não exige login), então o endpoint responde sem sessão.
- `harness_base_pme/settings/prod.py`: `SECURE_REDIRECT_EXEMPT = [r"^health/$"]` — sem isso o `SECURE_SSL_REDIRECT` devolvia `301` para o healthcheck interno (HTTP puro no container, TLS no proxy de borda) e o Docker marcaria a imagem como unhealthy mesmo com a app no ar.
- **Testes**: `harness_base_pme/tests/test_health.py` — 6 funções (`resolve`/`reverse`, 200 com banco ok, anônimo sem redirecionamento para login, 405 em POST, 503 em falha de banco sem vazar o erro do driver, 200 com `SECURE_SSL_REDIRECT` ligado). TRACE `sha256:9c75b9a1`.
- Residual: não há endpoint de *readiness* separado (liveness e readiness são o mesmo `SELECT 1`); Prometheus/OpenTelemetry não consomem este endpoint ainda (Fase 7).

**T172 (implementada, aguardando validação conjunta):**

- **Problema achado**: `STATIC_ROOT` **não existia** → `collectstatic` do `Dockerfile` falhava, mas a falha estava mascarada por `2>/dev/null || true`; em produção (`DEBUG=False`) nem o gunicorn nem o `staticfiles` do Django servem arquivos → **todo CSS/JS devolvia 404**. O volume `static_files:/app/staticfiles` no Compose ainda piorava: volume nomeadostarted vazio só na primeira criação e, depois, servia estáticos velhos de imagem antiga.
- `pyproject.toml`/`uv.lock`: `whitenoise>=6.8` (6.12.0) declarado — WSGI não serve estáticos e não há proxy de estáticos no Compose.
- `harness_base_pme/settings/base.py`: `STATIC_ROOT = BASE_DIR / "staticfiles"`; `WhiteNoiseMiddleware` logo após `SecurityMiddleware`; `STORAGES["staticfiles"] = "whitenoise.storage.CompressedStaticFilesStorage"` (comprimido + cache imutável, **sem** manifest — os `{% static %}` do projeto apontam para arquivos do admin, e o manifest quebraria o build se algum fosse referenciado e não coletado).
- `harness_base_pme/settings/dev.py`: `WHITENOISE_USE_FINDERS = True` (dev serve pelos finders, sem `collectstatic` a cada mudança).
- `Dockerfile`: `collectstatic` sem máscara de erro (`DJANGO_SETTINGS_MODULE=...settings.dev` — não acessa banco nem segredos, então o build não precisa de credenciais; o backend de estáticos é o mesmo vindo do `base.py`).
- `docker-compose.yml`: removidos o volume `static_files:/app/staticfiles` e sua declaração (estáticos viajam na imagem; volume nomeado servia cache velho).
- **Testes**: `harness_base_pme/tests/test_static.py` — 4 funções (`STATIC_ROOT` definido, WhiteNoise no middleware + `STORAGES`, `WHITENOISE_USE_FINDERS` no dev, e `GET /static/css/base.css` → **200 `text/css` com `DEBUG=False`**). TRACE `sha256:9c75b9a1`.
- Residual: sem hash de arquivo no nome (sem manifest) o cache de CDN depende do `Cache-Control` do WhiteNoise; upgrade de `CompressedStaticFilesStorage` para `CompressedManifestStaticFilesStorage` fica para quando existir proxy de borda.

**T174 (implementada, aguardando validação conjunta):**

- **Problema achado**: o `CELERY_BEAT_SCHEDULE` existia no `base.py` com 5 entradas (`executar-agendamentos` 60s, `expirar-sessoes-presas` 300s, `limpar-sandboxes-orfas` 600s, `marcar-rag-pendentes-obsoletos` 600s, `sincronizar-gastos-mensais` 86400s), mas o Compose **não tinha serviço de beat** → em produção nenhum agendamento rodava: os agendamentos de agentes (T044), o sweeper de sessões presas (T126), a limpeza de sandboxes (T136), o marcador de RAG pendente (T144), o espelho de gastos (T147) e a conformidade LGPD/PL 2338 (documentada no `AGENTS.md` como diária) eram código morto. Além disso a conformidade só existia como `manage.py compliance_run` (uso manual).
- `docker-compose.yml`: serviço `celery-beat` (`celery -A harness_base_pme beat -l info --schedule /app/data/celerybeat-schedule`, mesma imagem `harness-base-pme:local`, volume `./data`), dependente de `migrate` (T173), `redis` e `celery` (worker precisa existir para consumir). Removido o `version: "3.9"` obsoleto (warning do Compose v2).
- `observabilidade/tasks.py` (novo): `compliance_diario(dias=90)` — anonimização + classificação de risco + retenção **por tenant**, com `transaction.atomic` por tenant e `try/except` por tenant: um tenant problemático não impede a limpeza dos demais; devolve o consolidado (`anonimizados`, `classificados`, `removidos`, `tenants_com_falha`).
- `harness_base_pme/settings/base.py`: entrada `compliance-diario` (86400s) → `observabilidade.tasks.compliance_diario` (path importável, igual às outras entradas).
- **Testes**: `harness_base_pme/tests/test_celery_beat.py` — 8 funções (serviço de beat com `--schedule` e dependências corretas, `migrate` obrigatório em app/celery/beat, **parametrizada** verificando que cada entrada do schedule importa e tem o atributo, presença dos agendamentos críticos, compliance diária = 86400s, task registrada com `max_retries=2`). TRACE `sha256:9c75b9a1`.
- Residual: `compliance_diario` chama `limpar_retidos(tenant_id, dias=...)` — a assinatura estrita por tenant entra em **T181** (próxima ação); enquanto isso o beat novo apontaria para a função global anterior.

**T175 (implementada, aguardando validação conjunta):**

- **Problema achado**: `prod.py` ligava `DEBUG=False` e TLS, mas **não validava nada** — com o `.env` de exemplo (`DJANGO_SECRET_KEY=troque-por-uma-chave-secreta-forte`, `ALLOWED_HOSTS=localhost,127.0.0.1`, `DATABASE_URL=postgresql://harness:harness@...`) o servidor de produção subia com chave pública do repositório, senha trivial e o fallback SQLite do `base.py` como "produção". Além disso o Compose fixava `DATABASE_URL=postgresql://harness:harness@postgres:5432/...` **hardcoded**, enquanto o serviço `postgres` usava `${POSTGRES_PASSWORD}`: com senha trocada no `.env` o banco subia com uma senha e a app tentava outra (falha de autenticação).
- `harness_base_pme/settings/_producao.py` (novo): política de produção isolada e sem efeito colateral — flags de HTTP/TLS (`SECURE_HSTS_SECONDS=31536000`, `HSTS_INCLUDE_SUBDOMAINS`, `CONTENT_TYPE_NOSNIFF`, `X_FRAME_OPTIONS=DENY`, `SECURE_PROXY_SSL_HEADER` para proxy de borda) e `checar_producao(...)`, que recusa: `DEBUG=True` no ambiente, `SECRET_KEY` vazia/curta (<50)/igual ao placeholder do repo, `ALLOWED_HOSTS` vazio ou com curinga, SQLite, banco sem host/senha e senas triviais (`harness`, `postgres`, `admin`, `changeme`, `senha`, `password`, `123456`). Todos os problemas são reportados **de uma vez** (uma ida ao log, um deploy parado).
- `harness_base_pme/settings/prod.py`: aplica a política com `from ._producao import *`, força `DEBUG=False` e chama `checar_producao(...)` **no import** → `ImproperlyConfigured` derruba o startup (gunicorn/migrate/beat não abrem). `LOGGING` do prod passou de `WARNING` para `INFO` (o compliance e a auditoria em JSON sumiam em produção).
- `docker-compose.yml`: `DATABASE_URL` dos 4 serviços Django agora interpola `${POSTGRES_USER:-harness}:${POSTGRES_PASSWORD:-harness}@postgres:5432/${POSTGRES_DB:-harness_base_pme}` — mesma credencial que o serviço `postgres` usa (verificado com `docker compose config`: senha do `.env` chega em app/migrate/celery/beat).
- **Testes**: `harness_base_pme/tests/test_settings_prod.py` — 14 funções (config saudável passa; `SECRET_KEY` fraca em 3 variações; hosts vazio/nulo/curinga/curinga-suffix; SQLite; senha trivial; banco sem senha e sem host; `DEBUG=True`; todos os problemas de uma vez; hardening de HTTP). TRACE `sha256:9c75b9a1`.
- **Smoke** (offline): import do `prod.py` com config de exemplo → `ImproperlyConfigured`listando 3 problemas; com chave forte + host real + senha forte → `setup()` OK, `DEBUG=False`, HSTS ativo, `SECURE_REDIRECT_EXEMPT=['^health/$']`.
- Residual: a guarda só roda no perfil `prod` — deploying com `DJANGO_SETTINGS_MODULE=...settings.dev` escapa dela (mitigação: o Compose fixa `prod` explicitamente em todos os serviços Django); a senha do Compose ainda tem fallback `harness`, aceito pelo Compose mas **recusado** pelo guard (o efeito desejado é derrubar o deploy até a senha ser trocada).

**T176 (implementada, aguardando validação conjunta):**

- **Problema achado**: `obter_adaptador_vault()` aceitava **qualquer** `VAULT_MODE` que não fosse exatamente `"hashicorp"` e devolvia o `VaultMock` — ou seja, `VAULT_MODE` ausente (default `"mock"` do `base.py`), typo (`"moco"`, `"HashiCorp"`) ou string vazia caíam **silenciosamente** no mock. E o mock grava a chave Fernet em `<ref>.meta`, **ao lado** do token, em `BASE_DIR/.vault/` dentro do container: quem tem acesso ao volume recupera toda chave BYOK dos tenants. Além disso o `VAULT_MODE=mock` do `.env` é o default, ou seja, um deploy de produção nunca reclamava.
- `billing_byok/services/vault.py`:
  - `MODOS_CONHECIDOS = ("mock", "hashicorp")` + `_exigir_modo_suportado()`: modo desconhecido → `VaultIndisponivel` com a lista de valores aceitos (nunca degradação silenciosa);
  - `_recusar_mock_fora_de_debug()`: `mock` com `DEBUG=False` → `VaultIndisponivel` explicando que a chave Fernet fica ao lado do token e apontando o T010;
  - modo normalizado (`strip().lower()`) antes da validação, para que `" HASHICORP "` não vire modo desconhecido;
  - `hashicorp` continua falhando com mensagem explícita de que o adaptador real (`hvac`) é o T010 — sem inventar criptografia que não existe;
  - docstrings do módulo e do `VaultMock` ajustadas: o mock é ofuscação de desenvolvimento, não criptografia de produção.
- Escopo deliberado: o bloqueio é **no ponto de uso**, não no startup. Assim o app sobe em produção com chaves da plataforma, e apenas os fluxos que dependem de segredo de tenant (BYOK, credenciais MCP) falham alto e visível — um deploy não fica impossível até o `hvac` existir.
- **Testes**: `billing_byok/tests/test_vault_modo.py` — 9 funções (mock ok em DEBUG, mock recusado fora de DEBUG com mensagem, `hashicorp` → T010, 5 modos desconhecidos, normalização de modo, e todos os consumidores — `agente_runtime.grafo.modelo` e `billing_byok.services.roteador` — passando pelo mesmo portão). TRACE `sha256:9c75b9a1`.
- **Smoke**: 6 combinações de `VAULT_MODE`×`DEBUG` conferidas (mock/dev → `VaultMock`; as outras cinco → recusa com a mensagem esperada).
- Residual: sem adaptador HashiCorp, um tenant com BYOK configurado recebe erro no momento de gravar/ler a chave; `.vault/` segue existindo em desenvolvimento (fora do Git por `.gitignore`, fora da imagem por `.dockerignore` — T179).

**T177 (implementada, aguardando validação conjunta):**

- **Problema achado**: o `docker-compose.yml` publicava no host, em todas as interfaces, `5432` (PostgreSQL com senha), `6379` (Redis sem senha), `7474`/`7687` (Neo4j Community) e `6006` (Phoenix) — qualquer máquina da rede local/LAN com alcance no host acessava o banco, o broker, o grafo e a telemetria do produto.
- `docker-compose.yml`: removidos os blocos `ports` de `postgres`, `redis`, `neo4j` e `phoenix`, com comentário explicando que o acesso vem da rede do Compose. O `app` continua publicando `8000:8000` (é a superfície do produto) — nenhum outro serviço publica nada. O overlay também deixa `migrate` e `celery` sem porta.
- `docker-compose.dev.yml` (novo): dev local continua alcançando PostgreSQL (necessário para os testes de RAG/pgvector) e, opcionalmente, Redis/Neo4j/Phoenix — com binding **`127.0.0.1:`** (inalcançável a partir da rede). O nome **não** é o do override automático do Compose (`docker-compose.override.yml`), então `docker compose up` em produção não aplica o arquivo: o overlay exige `-f docker-compose.yml -f docker-compose.dev.yml` explícito.
- Docs atualizados para o novo comando: `AGENTS.md`, `docs/distribuicao.md`, `docs/standards/cicd.md` e `README.md`.
- **Validação**: `docker compose config` (render real, com `.env` temporário fora do repo) → produção publica **1** porta (a do app) e o par com overlay publica **6**, todas em loopback.
- **Testes**: `harness_base_pme/tests/test_compose_portas.py` — 5 funções (nenhum serviço interno com `ports` em produção, app publica 8000, overlay só em `127.0.0.1:`, overlay não mexe em nenhuma outra chave, ausência de `docker-compose.override.yml`). TRACE `sha256:9c75b9a1`.
- Residual: para acesso administrativo a um serviço interno (psql, redis-cli) o operador precisa de `docker compose exec` ou do overlay; quem usa ferramentas de GUI precisa ligar o overlay explicitamente.

**T178 (implementada, aguardando validação conjunta):**

- **Problema achado (nomes)**: dos 28 nomes de variável lidos pelos settings, **13 não existiam no `.env.example`** — `COLECAO_VETORIAL`, `MODELO_EMBEDDINGS`, `NEO4J_TIMEOUT`, `LANGGRAPH_CHECKPOINTER_SQLITE`, `HARNESS_DEFAULT_PROVIDER`, `HARNESS_DEFAULT_MODEL`, `OTEL_SERVICE_NAME`, `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT`, `PHOENIX_HOST`, `PHOENIX_PORT`, `OBSERVABILIDADE_RETENCAO_TOTAL_DIAS` e `OBSERVABILIDADE_RETENCAO_COMPLETA_DIAS` (retenção, T116/T181) e o próprio `EGRESS_ALLOWED_DOMAINS` (que o `.env` listava mas o operador não sabia se era lido) — operador que mudasse a variável não tinha onde ver o efeito, e o padrão de egress (T134) não era documentado no lugar de uso.
- **`.env.example` reescrito** com todas as 28 variáveis agrupadas por domínio (Django, banco, BYOK/vault, sandbox+egress, RAG, checkpoint, modelo padrão, observabilidade, retenção), cada bloco com o valor default real do código ( conferido no `base.py`: `intfloat/multilingual-e5-large`, `rag_documentos`, `NEO4J_TIMEOUT=10`, retenção 180/90) e comentário de impacto. `POSTGRES_DB/USER/PASSWORD` documentados como as variáveis que alimentam o `DATABASE_URL` interpolado no Compose. `VAULT_MODE=mock` com aviso de que é exclusivo de desenvolvimento (T176) e cabeçalho apontando o guard de produção (T175) e `docs/distribuicao.md`.
- **Egress fechado por rede**: `postgres`, `redis`, `neo4j` e `phoenix` passaram para a rede `backend` com `internal: true` — conversam entre si e com o app, mas **não têm rota para a internet** (nem DNS externo para exfiltração). Só `app`, `celery` e `celery-beat` ficam também na rede `frontend`, que tem egress para os provedores de LLM. `migrate` fica só na `backend` (só fala com o banco). Antes, todos os serviços compartilhavam a rede `default` com egress.
- **Testes**: `harness_base_pme/tests/test_env_e_rede.py` — 13 funções: **toda variável lida pelos settings existe no `.env.example`** (varredura por AST dos ajustadores `env/env.list/env.int/...`), toda variável fixa no Compose existe no exemplo ou é de container conhecido, `backend.internal is True`, dados só na `backend`, app/workers nas duas, `migrate` só na `backend`, todo serviço declara rede (ninguém na `default` implícita), healthcheck do app e do Dockerfile apontam `/health/`, aviso de `VAULT_MODE=mock`, parametrizado de healthcheck nos serviços de dados e `service_healthy` só para quem tem healthcheck.
- **Verificação**: `docker compose config` renderiza `backend {internal: true}` e `frontend`; gates `ruff check .` + `ruff format --check` (apps do CI, 478 arquivos) + `git diff --check` limpos.
- Residual: egress do *app* segue livre por destino (exige proxy egress para allowlist por domínio; o allowlist por domínio já vale para a sandbox em T134); `EGRESS_ALLOWED_DOMAINS` documentado mas sem enforcement no tráfego do processo Django.

**T179 (implementada, aguardando validação conjunta):**

- **Problema achado (Git)**: `data/langgraph.sqlite3-shm` e `data/langgraph.sqlite3-wal` estavam **versionados** (28 MB de banco de checkpointer no repositório; o `.gitignore` cobria `data/langgraph.sqlite3`, mas não as laterais de WAL/SHM — padrão do SQLite). Nenhum sandbox/`.env`/`.vault` estava exposta.
- **Problema achado (imagem)**: o `Dockerfile` faz `COPY . .` e o `.dockerignore` **não** bloqueava `data/` — o build context carregava o checkpointer LangGraph (conteúdo de sessão), o banco vetorial ChromaDB, as sandboxes e (a partir de T174) o schedule do beat para dentro das camadas da imagem. O volume `./data:/app/data` mascara isso **em runtime**, mas o dado continuava no histórico da imagem, e o serviço `migrate` nem tinha volume.
- `.gitignore`: bloco "estado runtime (T179)" com `data/` inteiro (mais `!data/.gitkeep` para o diretório existir), `*.sqlite3`/`-wal`/`-shm`/`*.db`, `staticfiles/`, `media/`, `celerybeat-schedule*`, `.env.*.local` e `_tmp_*`.
- `.dockerignore`: mesma cobertura com o motivo explícito, mais `=*`.
- Destrack: `git rm --cached data/langgraph.sqlite3-shm data/langgraph.sqlite3-wal` (arquivos preservados em disco; o índice passa a ter a remoção pendente — o commit fica a cargo de quem fecha a feature).
- Removido `_tmp_writer.py` (8 bytes, `print(1)`, sem referência em lugar nenhum).
- **Testes**: `harness_base_pme/tests/test_ignore_operacional.py` — 31 casos (11 caminhos de runtime × 2 arquivos de ignore, 3 arquivos de código × 2 arquivos garantindo que as regras novas não engolem código, `git ls-files` sem nenhum artefato de runtime — com `skip` quando não há Git —, e `.env`/`.vault` ignorados).
- **Validação**: simulação do build context com as regras do `.dockerignore` → 494 caminhos ignorados e **zero** arquivos de `data/`, `*.sqlite3`, `*.db`, `.vault` ou `_tmp_*` no contexto; `git ls-files` (965 arquivos) sem nenhum artefato de runtime.
- Observação de estado: o índice **já tinha** 236 remoções de `.claude/` staged antes desta ação; as 2 entradas de `data/` somam-se a elas.
- Residual: `data/.gitkeep` ainda não foi criado (opcional; sem ele o diretório nasce vazio no clone e os serviços o montam na primeira subida); imagens antigas com o estado runtime continuam nos registries — precisa de rebuild/rotagem.

**T180 (implementada, aguardando validação conjunta):**

- **Problema achado (onboarding interno)**: o portal do super admin (`super_admin/views.py::tenant_form`) criava `Tenant` + `Department` + `Employee` — e **nada mais**. O tenant ficava sem `TenantByokConfig` (logo sem plano: telas de billing, orçamento T147 e BYOK sem destino) e sem `GovernanceLevel` (formulário de funcionários com queryset vazio e `auditoria/views.py` negando `pode_ver_auditoria` a todos). Dois caminhos de onboarding, um só completo — o `seed_demo` (T104) era o único que criava a config BYOK.
- **Problema achado (planos)**: só existia "Plano Pro" (vindo do `seed_demo`, com `max_monthly_tokens` no default de 1M) — nenhum catálogo para um ambiente novo escolher.
- `multi_tenant/onboarding.py` (novo): `provisionar_tenant(...)` — fonte única do invariante "tenant mínimo válido", em `transaction.atomic` e devolvendo um `TenantProvisionado` frozen (tenant, departamento, admin, config, nível_padrao). Cria tenant ACTIVE, departamento, admin com `is_tenant_admin` + `is_department_admin`, nível de governança "Operador" e `TenantByokConfig` ligado ao plano. `PERMISSOES_NIVEL_PADRAO` concede o essencial para operar agentes (`pode_criar_agentes`, `pode_executar_rotinas`, `pode_ver_auditoria`) e **não** concede gestão de pessoas/departamentos/billing — essas ficam com o admin do tenant. Nenhuma chave de API é gravada (BYOK entra pelo Vault).
- `billing_byok/services/planos.py` (novo): `CATALOGO_PADRAO` (Starter 49 / Pro 199 / Enterprise 799, com limites e tokens coerentes por faixa) + `garantir_planos_padrao()` (idempotente, **não** sobrescreve preço já ajustado — decisão comercial é da operação) e `plano_padrao()`.
- `super_admin/views.py`: o POST de criação de tenant passa a chamar `provisionar_tenant` (um tenant criado pela UI agora nasce com plano e nível de governança).
- `interface_no_code/management/commands/seed_demo.py`: usa `provisionar_tenant` no caminho novo e, em tenant já existente do mesmo dono, completa o que falta (config BYOK + admin flags) sem duplicar; mantém as guardas T104 (recusa `DEBUG=False`, aborta tenant de terceiros, sem chaves BYOK).
- **Testes**: `multi_tenant/test_onboarding.py` — 12 funções (catálogo criado, idempotente e sem sobrescrever preço, limites coerentes, plano padrão no catálogo; tenant completo, nível sem gestão/billing, atomicidade, guardas de nome/usuário, plano informado; `seed_demo` gera o invariante comum e é idempotente sobre tenant pré-existente; e o portal do super admin cria tenant com plano + nível + admin). TRACE `sha256:9c75b9a1`.
- Residual: `seed_demo` fixa `max_monthly_budget=500.00` no tenant demo (ajuste fino de demo, não do onboarding); super admin ainda não permite escolher o plano na criação (usa sempre o padrão).

**T181 (implementada, aguardando validação conjunta):**

- **Problema achado (P0 de compliance)**: `limpar_retidos(dias)` rodava `AgentTraceEvent.objects.filter(created_at__lt=cutoff).delete()` e `CustoRecurso...delete()` **sem nenhum filtro de tenant** — a rotina de conformidade de uma empresa apagava o histórico vencido de **todas** as outras. Agrava: `compliance_run` chamava `limpar_retidos` uma única vez, fora do laço de tenants, e `OBSERVABILIDADE_RETENCAO_TOTAL_DIAS`/`_COMPLETA_DIAS` (criados em T116) **não eram lidos em lugar nenhum do código** — a retenção era fixa em 90 dias, não configurável.
- `observabilidade/compliance.py`:
  - `limpar_retidos(tenant_id, *, dias=None, dias_auditoria=None, dry_run=False) -> dict[str, int]` — **`tenant_id` é obrigatório** (`ValueError` com a trava "nunca roda cross-tenant"), prazos vêm dos settings quando não informados, `dry_run` conta sem remover (previsibilidade para operação) e o retorno é o **detalhamento por tabela**.
  - novo `_consultas_retencao(...)` centraliza os querysets, cada um **escopado ao tenant**: `trace_events`, `custos`, `passos_sessao`, `sessoes` (operacional) e `auditoria_execucao`, `aprovacoes` (prazo completo da PL 2338). Antes só 2 das 6 tabelas eram tratadas.
- `observabilidade/management/commands/compliance_run.py`: a retenção passou a rodar **dentro** do laço de tenants; novos `--dias`, `--dias-auditoria` e `--dry-run` (antes `--dias` tinha default fixo 90); leitura com `.unscoped()` e justificativa (rotina de plataforma). A chamada global que existia foi removida.
- `observabilidade/tasks.py` (`compliance_diario`, T174): usa a nova assinatura, consolida `removidos_por_tabela` e o total.
- **Testes**: novo `observabilidade/tests/test_retencao_tenant.py` — 7 funções (**retenção de um tenant não apaga dados de outro**, cobertura das 4 tabelas operacionais, trilha de auditoria que sobrevive ao prazo operacional mas some com `dias_auditoria` curto, prazos vindos do settings, `tenant_id` obrigatório, sessão de sistema sem employee não é órfã nem quebra a contagem) + `observabilidade/tests/test_compliance.py` atualizado para a nova assinatura (limpa antigo, não limpa recente, `dry_run` não apaga, `ValueError` sem tenant). TRACE `sha256:9c75b9a1`.
- Residual: sessões de automação (sem `employee`) não são atingíveis pelo recorte por tenant — ficam para uma política de "sessões de sistema" própria; a migração de dados antigos (anterior à correção) pode ter removido dados entre tenants, e o dano é irreversível.

**T182 (implementada, aguardando validação conjunta):**

- **Problema achado (nada chegava ao destino)**: (1) `observabilidade/instrumentador.py::instrumentar()` **nunca era chamada** — não havia bootstrap em lugar nenhum, então `OTEL_HABILITADO=True` não produzia span algum; (2) `CallbackRoteador.depois_da_chamada()` montava os dados da chamada LLM (tenant, modelo, tokens, latência) e o **`RoteadorLLM` descartava o retorno** — o callback era um beco sem saída; (3) o endpoint OTLP default do `base.py` apontava para `localhost:4318` (coletor inexistente) enquanto o Compose só tem o Phoenix; (4) `observabilidade/dashboard.py` era **código morto**: o template `observabilidade/dashboard.html` não existia, não havia `urls.py` e nada incluía o app — e `metricas_tenant(tenant_id)` sem autenticação devolveria os números de **qualquer** tenant.
- `observabilidade/apps.py::ready()`: chama `instrumentar()` no boot do processo (idempotente), pulando `migrate`/`makemigrations`/`collectstatic`/`shell`/`test`, e envolvido em `try/except` — telemetria nunca derruba a subida da aplicação.
- `observabilidade/callback_roteador.py`: novo `_emitir_span()` publica `harness.llm.call` com atributos `harness.tenant_id`, `llm.provider`, `llm.model`, tokens (incluindo `gen_ai.usage.total_tokens`) e `llm.duration_ms`, mais evento `llm.reasoning` quando há raciocínio. **Prompt e resposta não vão no span** (a política LGPD anonimiza prompts; exportar texto para um coletor criaria cópia sem retenção controlada). Sem tracer (OTEL desligado) é no-op; exceção de export engolida com log em debug.
- `observabilidade/dashboard.py`: `requerir_observabilidade` (login + mesma regra de permissão da auditoria: admin de departamento/tenant, `pode_ver_auditoria` ou superuser), `_tenant_permitido` e escopo por tenant em `metricas_tenant`/`metricas_agente` (403 para empresa/agente alheio) — o vazamento cross-tenant só não explorava porque a rota não existia.
- `observabilidade/templates/observabilidade/dashboard.html` (novo) e `observabilidade/urls.py` (novo, `app_name="observabilidade"`), com `path("observabilidade/", include(...))` na raiz: o dashboard deixa de ser órfão.
- `docker-compose.yml`: `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://phoenix:6006/v1/traces` e `PHOENIX_HOST=phoenix` nos 4 serviços Django (o destino agora é o serviço real da rede, não `localhost`); `.env.example` documenta a diferença entre endpoint no host e dentro do Compose.
- `harness_base_pme/settings/dev.py`: corrigido `_format_session_end` — `status_color` era atribuído e nunca usado, então sessões `FAILED`/`WAITING` apareciam em ciano em vez de vermelho/amarelo.
- **Testes**: `observabilidade/tests/test_observabilidade_ativa.py` — 14 funções (bootstrap chama `instrumentar`, pula comandos de build/teste, não derruba o boot, AppConfig registrado; span emitido com atributos, **sem prompt/resposta**, callback sem tracer e com tracer quebrado; OTEL desligado liga nada, endpoint configurado chega ao exporter; dashboard embute o destino configurado; 403 para anônimo, para funcionário sem permissão, e para tenant/agente alheios com 200 no próprio tenant). TRACE `sha256:9c75b9a1`.
- **Validação**: `ruff check .` limpo, `ruff format --check` nos apps do CI (485 arquivos) limpo, `git diff --check` limpo, `docker compose config --services` OK, template compila e as 3 rotas resolvem.
- Residual: o embed do Phoenix depende de framing permitido pelo próprio Phoenix (a página sempre mostra o link direto); `metricas_agente` ainda não filtra por período do tenant superuser explicitamente (confia no agente); não há teste de integração com o Phoenix real (validar na rodada conjunta exige subir o serviço).

**T190 (implementada, aguardando validação conjunta):**

- **Estado encontrado**: o `.github/workflows/ci.yml` já tinha `lint` (ruff check + format nos apps) e `test` (`django check`, `makemigrations --check --dry-run`, `pytest` com serviço `pgvector/pgvector:pg16`). Faltavam três coisas para o gate valer como "impede regressão" de deploy.
- `timeout-minutes` em todos os jobs (10/10/30): teste pendurado passou a custar minutos limitados em vez de travar a fila.
- `uv lock --check` explícito no `lint`: quando o `pyproject.toml` e o `uv.lock` divergem, o erro sai nomeado em vez de aparecer como falha de `uv sync --frozen`.
- **Novo job `deploy`** (depende de `lint`, sem serviços — rápido): renderiza o Compose com `.env.example` e falha o PR se (a) algum dos 8 serviços faltar (`app`, `migrate`, `celery`, `celery-beat`, `postgres`, `redis`, `neo4j`, `phoenix` — T173/T174), (b) houver **mais de uma** porta publicada no host (T177), (c) a rede `backend` não for `internal: true` (T178), (d) o `Dockerfile` não usar `gunicorn` (T170) ou tiver o `collectstatic` com falha mascarada por `|| true` (T172). Antes essas invariantes só existiam como teste Python; o render real do Compose nunca era validado.
- Env comum (`DJANGO_SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`) extraído para o bloco `env:` do workflow, eliminando a repetição em 3 passos.
- **Validação local** (mesmos comandos do job): `docker compose config -q` → OK; serviços = 8 esperados; `published: 1`; `internal: true` presente; `gunicorn` e `collectstatic --noinput` sem máscara presentes; `ci.yml` parseia com os 3 jobs e timeouts. Rodado num diretório temporário para não criar `.env` no repositório.
- Residual: o job `deploy` não faz `docker build` (build real é o smoke de release, T194) e não valida a UI do Compose em navegador; `pytest` no CI roda o banco Django em SQLite por padrão e o Postgres só é usado pelo `rag/base_vetorial_pgvector.py` (via `POSTGRES_*`) — comportamento intencional e já documentado em `docs/standards/cicd.md`, que foi atualizado com o novo job e os timeouts.

**T191 (implementada, aguardando validação conjunta):**

- **Medição da dívida real**: `ruff check --select E,F,W,B,UP,I .` → **660 achados** (`F401` 214 imports não usados, `I001` 196 imports fora de ordem, `E501` 174 linhas longas, `F841` 21 variáveis mortas, resto menor). Zerar isso não cabe em uma ação e o protocolo proíbe "melhorar" código adjacente — a saída correta é **tornar a dívida visível e não-crescente**, com a decisão de type check registrada.
- `scripts/lint_ratchet.py` (novo): roda `ruff check --select E,F,W,B,UP,I --statistics`, compara com `scripts/lint-baseline.txt` e **falha se alguma regra aumentar** ou surgir regra nova; passa (e sugere `--update`) quando a dívida cai. Contagem **por regra**, não só total — aumentar uma regra e reduzir outra não compensa. `ruff` é chamado via `sys.executable -m ruff`, então usa o ambiente do lock (reprodutível).
- `scripts/lint-baseline.txt` (novo, gerado): baseline de 660 achados em 18 regras.
- `docs/standards/qualidade-estatica.md` (novo): registra a **decisão explícita de não adotar mypy/pyright no CI agora** — passivo de ~5 mil linhas com hints parciais e dependências sem stubs (LangGraph, LangChain, OTEL, chromadb, neo4j, hvac), ganho concentrado nas bordas de serviço (cobertas por hints + testes de contrato) e custo de manter uma segunda lista de dívida. Traz **3 gatilhos para reconsiderar** (ratchet em zero, dependência com stubs oficiais em produção, ou dois+ bugs da mesma classe capturados só por tipos) e a ordem de pagamento da dívida por regra.
- `.github/workflows/ci.yml`: novo passo `Dívida de lint não pode aumentar (ratchet T191)` no job `lint`.
- `docs/standards/cicd.md`: gate do ratchet na tabela de gates obrigatórios + nota apontando a decisão e a ordem de pagamento.
- **Validação**: baseline gerado (660); gate passa com o baseline real (exit 0); baseline adulterado para 640 faz o gate **falhar** com o diff por regra (`F401: 200 -> 214`, `I001: 190 -> 196`, exit 1); restaurado volta a passar. `ruff check .` limpo, `ruff format --check` (apps do CI + o próprio script) limpo.
- Residual: `scripts/validate_traceability.py` (pré-existente) está fora do escopo de format do CI e continua não formatado; pagar `F401`+`I001` em lote é trabalho próprio (ação de refatoração, não desta).

**T192 (implementada, aguardando validação conjunta):**

- **Estado encontrado**: a automação tinha testes por camada (react_loop com modelo fake, views de chat, ajax, wizard) mas **nenhum teste atravessando a pilha inteira** — nada provava que mensagem do usuário vira tool executada + resposta persistida + auditoria + tela. Um corte entre view, task e grafo passaria a suíte inteira.
- `interface_no_code/tests/test_e2e_chat.py` (novo): 3 cenários com `@pytest.mark.django_db(transaction=True)` (necessário para o `transaction.on_commit` do T105 disparar) e **um único seam controlado** — `agente_runtime.grafo.runtime_react.construir_chat_model` trocado por um `ModeloE2E` (fake LangChain que pede tool na 1ª volta e responde na 2ª, com `usage_metadata` para o custo ser real). Todo o resto é código de produção: view `nova_sessao` → `executar_sessao` (eager) → gatekeeper (T147) → `RuntimeReact` real → ToolNode → `analise_sql` (DuckDB) → auditoria.
  1. `test_e2e_mensagem_ate_resposta_persistida`: sessão `COMPLETED`, `current_turn >= 2`, `ToolCallLog` de `analise_sql` gravado, mensagem final do assistente com o conteúdo da resposta e **com `trace.steps`** (T146/T165), `AgentTraceEvent` com tipos `llm` e `tool`, e `CustoRecurso(recurso="llm")` do tenant certo.
  2. `test_e2e_polling_e_pagina_mostram_o_afkao_final`: `/chat/<id>/ajax/` devolve `status=COMPLETED`, `current_turn` e `live_status` com steps; a página do chat renderiza a pergunta, a resposta e a sanfona (`<details>`).
  3. `test_e2e_tenant_sem_orcamento_falha_com_mensagem`: orçamento estourado → sessão `FAILED` **sem executar tool**, e o polling reporta `FAILED` (gate financeiro funciona no caminho real).
- Ambiente do fixture: tenant `ACTIVE` + `BillingPlan` + `TenantByokConfig` com orçamento, departamento, `GovernanceLevel` (criar agentes + executar rotinas) e usuário — ou seja, os pré-requisitos que `provisionar_tenant` (T180) formalizou.
- Detalhes de API conferidos no código antes de escrever (evitou três testes errados): o POST de criação usa `agente_id` + `mensagem` + `assunto` (`interface_no_code/views/chat.py:137`, e a cópia **morta** em `views.py:520` foi ignorada); o endpoint AJAX devolve apenas `status`/`current_turn`/`live_status` (sem HTML — quem renderiza a mensagem é a página, via polling que recarrega); `registrar_uso_llm` cria `CustoRecurso(recurso="llm")` e `AgentTraceEvent(tipo="llm")`; `_custo` lê `usage_metadata.input_tokens/output_tokens`.
- **O ratchet do T191 pagou o dividendo na primeira ação seguinte**: ele acusou `F841: 21 -> 22` (uma variável `user` não usada que eu mesmo havia escrito) e o gate falhou antes de qualquer commit; corrigido, o ratchet voltou a 660/660.
- **Validação**: `ruff check` + `format --check` limpos no app, `ratchet` 660 == 660, `git diff --check` limpo. O verde do cenário vem da rodada conjunta de testes (pytest ainda não executado por decisão do responsável).
- Residual: o modelo fake fixa `provider/model_name` como `unknown` (o `response_metadata` do nó não é populado), então o `custo` sai 0 — o valor em si é coberto por `billing_byok/tests/test_pricing.py`; E2E de sessão com gate de aprovação (WAITING) é coberto em `agente_runtime/tests/test_react_loop.py` e `test_gate_broker.py`.

**T193 (implementada, aguardando validação conjunta):**

- **Estado encontrado**: o isolamento era demonstrado por unidade (`multi_tenant/tests.py`, `auditoria/tests/test_conformidade.py`, helpers de escopo) mas não havia bateria **negativa de ponta a ponta** no nível HTTP, e a parte de matriz/filial (T135) só aparecia em testes de `papeis`. O critério "isolamento é demonstrado" pede o teste do **vazamento**, não do filtro.
- `interface_no_code/tests/test_isolamento.py` (novo): 8 funções negativas, todas exigindo negação explícita.
  - **Cross-tenant**: sessão de outra empresa em `/chat/<id>/` e em `/chat/<id>/ajax/` → 403/404 (nunca 200); a lista de agentes da tela mostra `Agente A` e **não** mostra `Agente B`; `AccessPolicyService.evaluate` com `ResourceScope` de outra empresa → `decision="deny"`, `risk_level="critical"` e motivo citando tenant.
  - **Matriz/filial**: `departments_no_escopo` do admin de matriz contém matriz **e** filial; o da filial é só a própria filial (a matriz não entra); `papel_do` deriva `ADMIN_PME` / `ADMIN_MATRIZ` / `SUPERVISOR_FILIAL` / `FUNCIONARIO` conforme a posição na unidade; admin de matriz tem escopo **restrito ao próprio tenant** (a filial de outra empresa nunca entra).
  - **Cache e checkpointer**: a chave do `LLMCache` carrega o tenant (`tenant-a` ≠ `tenant-b` para a mesma pergunta) — resposta de um tenant não serve para outro; `state_data` de sessões de tenants distintos não se misturam.
- APIs conferidas no código antes de escrever (evitou 3 testes errados): `AccessPolicyService.evaluate` é **keyword-only** e devolve `dict` (`decision`/`reason`/`risk_level`), exige `user`+`department`+`machine`+`resource_scope`; `ResourceScope` exige `name`/`scope_type`/`resource_id` (único) e **não** tem FK `department`; `MachineInstance` liga por `user` (não `employee`); o cache é `LLMCache` com `buscar/salvar(tenant_id, chave, ...)` e a chave completa em `_chave_completa`.
- **O ratchet do T191 funcionou de novo**: apontou `E501` (cabeçalho TRACE de 107 chars) e `F401` (import `GovernanceLevel` não usado) no próprio arquivo novo; corrigidos sem tocar no baseline (660 == 660).
- **Validação**: `ruff check .` limpo, `format --check` do app limpo, ratchet 660/660, `git diff --check` limpo, 8 funções de teste contadas por AST.
- Residual: `scripts/validate_traceability.py` exige hash de conteúdo no cabeçalho TRACE, enquanto os arquivos novos da feature usam o sha do commit (`9c75b9a1`) — divergência herdada das fases 5/6 e que cresce a cada arquivo novo; a matriz `traceability_matrix.md` também não foi atualizada com os arquivos novos. Ambos são consistência de tooling, não isolamento: ficam como ação própria.

**T194 (implementada, aguardando validação conjunta):**

- `scripts/smoke_release.sh` (novo, executável): prova que o **artefato de produção** funciona fora do pytest, com a mesma imagem e o mesmo Compose do deploy. 6 etapas: (1) **preflight** — docker/compose presentes e `.env` de produção (recusa placeholder de `SECRET_KEY` e senha `harness` com a mesma regra do guard T175, para o operador ver a causa em vez de container morrendo no boot); (2) `docker compose build app`; (3) `postgres` + espera do `service_healthy`; (4) **migrate one-shot** — falha se a saída tiver `traceback`/`error` (o T173 holds sem `--noinput` cego); (5) sobe o `app` e espera `/health/` responder 200 em até `--timeout` segundos, com asserts de payload `{"status": "ok"}`, `/login/` 200, **estático `/static/css/base.css` 200** (T172 WhiteNoise) e `/chat/` sem sessão → 302 (não 500); (6) **chat autenticado de verdade**: cria superusuário, provisiona tenant com `provisionar_tenant` (T180), faz login com CSRF do formulário real, cria agente/sessão via `POST /chat/nova/` e lê o polling `/ajax/`, sem precisar de chave de LLM. Resumo com lista de passos ok/falhas e exit code.
- Opções: `--skip-build`, `--keep-up`, `--skip-chat`, `--timeout N`; teardown derruba só o `app` (postgres e volumes preservados para investigação).
- **Validação local**: `bash -n` OK; `--help` OK; **preflight testado nos dois caminhos de falha** (sem `.env` → "`.env` ausente…"; com `.env.example` copiado → "DJANGO_SECRET_KEY ainda é o placeholder…"), cada um saindo com código 1 e o repo sem `.env` residual; os parsers de CSRF e de UUID foram validados contra um HTML/redirect de exemplo.
- **Por que não foi executado aqui**: o build instala ~240 pacotes (multi-GB) e compete com a rodada de testes que o responsável controla; a execução completa entra na validação conjunta. O CI de PR **não** roda este script (o job `deploy` do T190 valida compose/Dockerfile sem build, por desenho).
- Documentado o critério de uso em `docs/standards/cicd.md` (o smoke é o gate de release, não o de PR).
- Residual: o smoke não valida o worker/beat (só `app`), nem resposta real de LLM; se o tenant de smoke não tiver agente `PRONTO`, o script orienta a rodar com `--skip-chat` em vez de mascarar a falha.

**T195 (implementada, aguardando validação conjunta):**

- **Problema achado (metadata)**: o `pyproject.toml` tinha um bloco `[tool.setuptools] packages=[...]` **morto e incorreto** — `[tool.uv] package = false` significa que o projeto é uma aplicação servida da árvore de código (uv sync, sem wheel), então ninguém constrói esse pacote; e a lista estava incompleta (`agent_designer` não estava) e achatada (sem os subpacotes `harness_base_pme.settings`, `*.tests`, `*.services`, etc.), ou seja, se alguém rodasse `pip install .` levaria um pacote quebrado. Existia ainda um `harness_base_pme.egg-info/` na raiz, resíduo de um `pip install -e .` local.
- **Problema achado (versão)**: `version = "0.2.0"` só existia no `pyproject.toml` e num cabeçalho do README — o runtime não conseguia dizer qual versão está no ar, e a imagem Docker era sempre `harness-base-pme:local` (sem identificação de release, o que torna rollback ambíguo).
- `harness_base_pme/versao.py` (novo): `versao_atual()` lê `project.version` do `pyproject.toml` com `tomllib` (stdlib) e cacheia; devolve `DESCONHECIDA` se o arquivo faltar ou for inválido. **Fonte única de verdade**, sem constante duplicada.
- `harness_base_pme/views.py` (`/health/`): resposta passou a incluir `"versao"`, ou seja, um deploy é identificado por `curl /health/` sem entrar no container.
- `pyproject.toml`: bloco `[tool.setuptools]` removido e substituído por comentário explicando o modelo de distribuição (aplicação, imagem Docker como artefato).
- `docker-compose.yml`: tag versionada nos 4 serviços Django — `harness-base-pme:${HARNESS_VERSION:-latest}` (era `:local` fixo, que também não permitia manter duas versões lado a lado).
- `.env.example`: novo bloco `HARNESS_VERSION=0.2.0` documentando que a tag deve casar com `version` do pyproject e com a tag `vX.Y.Z` do git.
- `docs/distribuicao.md`: nova **seção 0 "Deploy de produção (Docker) — referência canônica"** (build → migrate one-shot → app/celery/beat → `curl /health/`), com tabela de regras (versão, config insegura, ordem de subida, agendamentos, portas, segredos, backup, upgrade, smoke). O documento vinha descrevendo só os dois instaladores de entrada e nenhum caminho de operação.
- **Testes**: `harness_base_pme/tests/test_versao.py` — 5 funções (versão casa com o `pyproject.toml` e é semver, `HARNESS_VERSION` do `.env.example` igual à do pyproject, os 4 serviços usam a tag versionada, ausência de `[tool.setuptools]` com `package = false`, e `/health/` reportando a versão). `test_deploy_compose.py` atualizado para a tag versionada + `celery-beat` na mesma imagem.
- **Smoke**: `versao_atual()` → `0.2.0`; `GET /health/` → `200 {"status": "ok", "versao": "0.2.0", "checks": {"database": "ok"}}`.
- Residual: `harness_base_pme.egg-info/` continua no disco local (já ignorado pelo `.gitignore`); se o produto passar a ser distribuído como pacote Python, o `[tool.setuptools]` volta a ser necessário com `find`/subpacotes — decisão de produto, não de hygiene.

**T196 (implementada, aguardando validação conjunta):**

- **Problema achado (claims não verificadas)**: `AGENTS.md` afirmava "13 providers, 51 testes", "42 presets (incl. 3 verticais BR), 11 testes", "4 etapas, 6 testes", "Wizard creator, 6 testes", "Pagina consolidada, 5 testes", "FK Employee, 11 testes". Números conferidos no código: `billing_byok/services/roteador.py` tem **16 provedores BYOK + 3 de plataforma** (não 13) e `billing_byok/tests/test_providers.py` tem **20** funções (não 51); `mcp_hub/presets/` soma **60** presets (não 42); `test_wizard.py` tem 3 funções (não 6); `test_configuracoes.py` tem 5 ✓; `skills/tests/test_analyzer.py` tem 8 (não 6). Como contagem de teste envelhece a cada PR e não é auditável pelo leitor, os itens passaram a apontar **o arquivo de teste** em vez de um número solto.
- `README.md`:
  - claims de conformidade qualificados: "Observabilidade e conformidade LGPD/PL 2338" → "rotina de conformidade **assistida por ferramenta, não certificada**"; a tabela de stack idem.
  - nova seção **"Status de conformidade (o que é e o que não é)"** com 7 linhas verificáveis e a linha explícita: **"Certificação LGPD/PL 2338 — Não há: não existe auditoria externa, selo ou laudo"**, mais o aviso de que o "risco geral BAIXO" impresso pelo `gerar_dpia` é valor de exemplo, não avaliação jurídica. Também registra o que ainda é dívida: sandbox exige daemon no host, adaptador HashiCorp do vault pendente (T010).
  - nova seção **"Operação de referência"** com o comando real de produção (build → `migrate` → `app/celery/beat` → `curl /health/`) e o link para `docs/operacao.md` (T197/T198).
- `AGENTS.md`: nova seção **"Produção, operação e qualidade (features 008, fases 6-7)"** com 15 linhas de garantia (item → arquivo → o que é garantido), a lista de **dívidas conhecidas** (T010 vault, `chromadb` no build, `interface_no_code/views.py` morto, scripts fora do format do CI, `traceability_matrix.md` sem os arquivos novos) e o gate novo de ratchet de lint. Isso impede que a próxima sessão "resolva" dívida por conta própria.
- **Validação**: contagens conferidas por AST sobre os arquivos reais (não por leitura), `ruff check .` limpo, `git diff --check` limpo.
- Residual: `docs/compliance.md` e `auditoria/README.md` ainda descrevem conformidade em termos amplos — a reescrita detalhada dessas peças é trabalho próprio (o README agora é a fonte de verdade do status, com link explícito); claims em templates (ex.: tela de auditoria mostrando "score de conformidade") devem ser lidos como indicador interno, não certificação — pendente de revisão de produto.

**T197 (implementada, aguardando validação conjunta):**

- **Problema achado**: não havia nenhum caminho de recuperação. O deploy ganhou, nas fases anteriores, janela de migrations (T173), health (T171) e estado runtime fora do Git (T179) — mas "como eu recupero isso se o banco morrer?" não tinha resposta em lugar nenhum, e backup sem restore testado é backup de papel.
- `scripts/backup.sh` (novo): `pg_dump -Fc` executado **por dentro do container** `postgres` (produção não publica porta do banco desde o T177, então um `pg_dump` no host seria impossível), com `--no-owner --no-privileges` para o restore funcionar em qualquer servidor. Grava `backups/<UTC>/harness.dump` + `manifest.json` (versão do app, versão do PostgreSQL, tamanho, **sha256** e **contagem exata de linhas por tabela**), **aborta se o dump sair vazio** (para não destruir o último backup bom) e rotaciona mantendo `KEEP_BACKUPS` (padrão 7). Decisão documentada: o Postgres é a fonte de verdade; ChromaDB/Neo4j são índices reconstruíveis a partir de `rag/`; sandbox e checkpointer são efêmeros.
- `scripts/restore_drill.sh` (novo): prova recuperabilidade **sem tocar em produção** — valida sha256 → cria o banco descartável `harness_restore_check` → `pg_restore --exit-on-error` → compara a contagem de **cada tabela** com o manifesto → dropa o banco. Só sai 0 se tudo conferir; `--manter` preserva o banco de drill para inspeção. O nome do banco de produção não aparece no script (garantido por teste).
- `docs/operacao.md` (novo, runbook): princípios, backup com agendamento cron e sinais de alarme, drill mensal, restore de incidente (6 passos, com backup antes de qualquer escrita e validação de versão de schema), **tabela de rollback** (bug de código → troca de tag; migration → inverso ou restore; dado destrutivo → restore; vazamento → revogar segredos primeiro), procedimento de upgrade, checklist de incidente de 15 minutos e referência rápida de comandos.
- `.gitignore`/`.dockerignore`: `backups/` ignorado nos dois (o dump tem dados de todos os tenants).
- **Execução real durante a ação** (não só escrita): `scripts/backup.sh` produziu dump + manifesto contra o Postgres local (`sha256` registrado, `rag_embeddings: 32` linhas) e `scripts/restore_drill.sh` restaurou em `harness_restore_check`, conferiu a contagem, descartou o banco e saiu com `DRILL OK`; o `sha256` do arquivo foi validado antes do restore. Backups locais removidos ao final.
- **Testes**: `harness_base_pme/tests/test_operacao_backup.py` — 8 funções (`bash -n` nos dois scripts, backup usa `pg_dump -Fc` + manifesto com sha256 + contagem exata — e **não** `n_live_tup`, que é estimativa, aborta em dump vazio, drill usa banco descartável e **não** contém o nome do banco de produção, drill valida integridade e conferência por tabela, `backups/` fora do Git e da imagem, runbook cobre backup/drill/rollback/upgrade).
- Residual: o drill exige um Postgres de pé (não roda no CI de PR — é operação mensal); o backup **não** cobre volumes do Neo4j/ChromaDB por decisão (reconstrução), o que significa tempo de reindexação após perda total; não há backup do Vault de chaves (é externo por definição).

**T198 (implementada, aguardando validação conjunta):**

- **Problema achado**: o runbook do T197 descrevia upgrade como uma sequência manual de 7 comandos, sem garantia de ordem, sem plano de migrations visível antes de aplicar e sem memória de qual versão estava no ar — ou seja, o rollback dependia da memória do operador.
- `scripts/upgrade.sh` (novo): pipeline explícito e reversível.
  - **preflight**: exige `.env`; mostra alvo, versão do `.env`, versão do `pyproject.toml` e versão anterior; avisa quando o alvo é `latest` (não reversível por tag);
  - **plano primeiro**: `manage.py migrate --plan` no app em produção e lista as migrations pendentes (ou "nenhuma pendente");
  - **`--dry-run`**: imprime os 6 passos e sai sem escrever nada;
  - **backup obrigatório** antes de qualquer escrita (`--sem-backup` existe só para ambiente efêmero de teste);
  - **registra a versão anterior** em `.upgrade-estado` antes de trocar, habilitando `--rollback` (sem argumentos, volta para a registrada; com `--versao`, volta para a informada);
  - sequência build → `migrate` (one-shot) → `up -d app celery celery-beat`; **se o `migrate` falha, o app não é reiniciado** (o sistema continua na versão anterior) e se o health não ficar ok, o erro manda rodar `--rollback`;
  - confere a `versao` reportada por `/health/` contra o alvo e avisa se divergir.
- **Retenção de dados no upgrade** (`docs/operacao.md` §4.1): tabela com o comportamento declarado de cada tipo de dado — Postgres (preservado, `migrate` só acrescenta), ChromaDB (preservado; rebuild só se a release indicar mudança de modelo, com documentos no Postgres), Neo4j (preservado/reconstruível), checkpointer (estado de execução, pode ser apagado sem perda de negócio), schedule do beat (recriado), Vault (nunca tocado pelo deploy; rotação é procedimento próprio) e retenção/anonimização (segue `OBSERVABILIDADE_RETENCAO_*` do ambiente, com `manage.py compliance_run --dry-run` para conferir). O script **não** contém nenhum `rm -rf data`, `docker volume rm` ou `DROP DATABASE` (garantido por teste).
- `.gitignore`/`.dockerignore`: `.upgrade-estado` ignorado (estado de runtime).
- **Validação**: `bash -n` OK; execução real do **dry-run** com `.env` temporário de produção (chave forte, senha forte, `DEBUG=False`, host real) → contexto correto, aviso de app fora do ar, plano de passos impresso, exit 0, **sem** criar `.upgrade-estado`; erro sem `--versao` e sem `.env` com mensagem clara; `.env` temporário removido e nenhum artefato residual no repo.
- **Testes**: `harness_base_pme/tests/test_upgrade.py` — 9 funções (sintaxe, falha sem `.env` antes de tocar em container, ordem backup → build → migrate, plano antes de aplicar, registro da versão anterior para rollback, **ausência de remoção destrutiva**, conferência de saúde/versão com caminho de escape, `.upgrade-estado` fora do Git e da imagem, runbook com a tabela de retenção).
- Residual: o upgrade completo (build + migrate + up) exige imagem construída e Postgres de pé — validado na rodada conjunta com `scripts/smoke_release.sh`; a migration invertível continua sendo decisão de autoria de cada migration (o runbook orienta o restore quando não há inversão).

**Rodada de validação conjunta (executada, 1 arquivo por processo):**

- **Método**: `pytest` arquivo a arquivo (1 processo por arquivo, sem xdist), com guarda de memória por arquivo (espera se `MemAvailable < 500MB`); Postgres local via overlay de dev. Motivo: máquina com 7,5GB e swap zram já em 71% — um processo por vez mantém o pico em ~1,6GB.
- **Cobertura**: **119 arquivos / 1102 funções de teste**, todos executados pelo menos uma vez. Estado final: **todos verdes**.
- **Bugs de produto encontrados e corrigidos pela rodada** (nenhum era visível por leitura):
  1. `interface_no_code/templates/base.html` **não tinha o bloco `head_extra`** → todo o head do chat (marked, highlight.js, **DOMPurify**, `escapeHtmlChat`, renderer) **nunca era renderizado** (conteúdo fora de bloco é descartado pelo Django). A sanitização do T163 estava inerte e a página não tinha Markdown.
  2. O XSS do T163 foi corrigido no template **errado**: a view renderiza `agent_designer/wizard_novo_agente.html`, que interpolava `doc.document_name` cru no `innerHTML`. Corrigido no template vivo e removido o duplicado morto.
  3. `verificacao/verificadores.py`: o registry guardava **classes** e o serviço chamava `verificador.verificar(artefato)` → `TypeError` engolido pelo best-effort → **nenhum `VerificationResult` era registrado** (T149 inoperante).
  4. `agente_runtime/grafo/nodes/agente_node.py`: o guard de orçamento salvava o `live_status` no banco mas **não devolvia** no estado → o step `limite_orcamento` se perdia no retorno (trace/polling sem o motivo).
  5. `agente_runtime/grafo/runtime_react.py`: no resume do gate, `_registrar_execucao_aprovacao` **duplicava** o pedido de execução (criava novo `pending_policy`) → a decisão humana aprovada **nunca executava a tool**. Agora reaproveita o pedido do ciclo interrompido (`pending_policy`/`pending_human`/`approved`).
  6. `agente_runtime/services/estado_sessao.py` + vault: guards baseados em `DEBUG` quebravam sob pytest (que força `DEBUG=False`). Novo `harness_base_pme/ambiente.py::em_producao()` decide pelo **perfil de settings**; aplicado no vault (T176) e no `seed_demo` (T104).
  7. `observabilidade/dashboard.py`: `metricas_agente` usava `AgentTemplate.objects.unscoped()` (inexistente) → **500** em vez de 403; e o superuser da plataforma era_negado por não ter `Employee`.
  8. `interface_no_code/views/chat.py`: GET de sessão alheia respondia **200** (chat vazio) em vez de 404 — buraco de consistência de autorização.
  9. `rag/base_vetorial_pgvector.py`: a consulta em união de camadas passava **um placeholder a menos** que os parâmetros (e na ordem errada) → `ProgrammingError` em toda busca multi-camada; e gravava o `chroma_id` textual numa coluna `id UUID` → `InvalidTextRepresentation` em toda indexação. Agora deriva `uuid5` determinístico por tenant + coluna `chroma_id` (`ALTER TABLE ... IF NOT EXISTS`).
  10. `ferramentas/transferencia.py`: contexto incompleto estourava `ValidationError` em vez do contrato `{"status": "erro"}` do T150.
  11. `interface_no_code/forms.py`: `kind` (matriz/filial) ficou **obrigatório** no form de departamento, apesar de o modelo ter default → cadastro sem o campo era rejeitado.
  12. `seed_demo` não era idempotente: a 2ª execução criava **um segundo `Employee`** para o mesmo usuário (UNIQUE em `user_id`).
- **Testes legados alinhados** (o modelo de permissões da fase 1–3 é mais estrito que o que eles pressupunham): `interface_flow` (employee virou admin de departamento — `compilar_skill` é `@requerir_supervisor`), `multi_tenant/tests.py` (o filtro `department()` só vale para modelo com as duas FKs; passou a usar `ExecutionRequest`), `test_seed_demo` (produção simulada por perfil), `rag/tests/*` (fakes de embedding com `tenant=`), `test_gate_broker` (marker `django_db`).
- **Arquivos meus corrigidos**: T165 (classes sem prefixo `Test*` não eram coletadas), T160 (`@patch` em `TestCase` injeta argumento), T174/T190 (tag de imagem desatualizada), T192 (fake de LLM stateful causava loop até `max_turns`), T193 (nome real `departments_no_escopo`), T181 (`ResourceScope` sem `department`), T126 (TTL de RUNNING preso é 24h), T163 (string do renderer), T197 (checagem de `n_live_tup` pegava o comentário).
- **Higiene**: `plugin/nativos/data_scientist/pytest.ini` não definia `DJANGO_SETTINGS_MODULE` (falha de settings ao rodar do diretório); stub `rag/tests.py` (60 bytes, sombreado pelo pacote `rag/tests/`) removido; `python_files` de `rag/tests.py` deixou de produzir exit 5.
- **Gates ao final da rodada**: `ruff check .` limpo · `ruff format --check` (491 arquivos) limpo · `git diff --check` limpo · ratchet em **658** (baseline rebaixado de 660 — a rodada *reduziu* a dívida) · `docker compose config` OK.
- **Performance**: `mcp_hub/tests/test_models.py` levou **30 min** (espera de rede) e é o gargalo da suíte; vale um timeout/marcação na próxima ação de qualidade.

**Rodada 2 — gargalos e correções pontuais (executada):**

- **Gargalo 1 — teste de 30 minutos eliminado**: `mcp_hub/tests/test_models.py` chegou a travar **1841s** numa execução e **21s** na seguinte, sem nenhuma chamada de rede no arquivo: foi stall de setup/import. Adicionado `pytest-timeout` (`pyproject.toml` + `uv.lock`) e `--timeout=300 --timeout-method=thread` no `pytest.ini`, com marcador `slow` para legado. Provado: teste de 60s com `--timeout=5` falha em **5,1s** em vez de esperar. Nenhum teste normal passa de ~50s, então 300s é folga enorme e ainda corta o travamento.
- **Gargalo 2 — superuser da plataforma barrado na gestão**: `_verificar_permissao_auditoria` exigia `Employee` **antes** de avaliar `is_superuser`, e `e_supervisor` (usado por auditoria, A2A e governança) idem. O super admin vem de `createsuperuser` e normalmente não tem vínculo — ou seja, o painel negava quem administra a plataforma, enquanto o portal `super_admin` aceitava. Corrigido na raiz: `e_supervisor` e `_verificar_permissao_auditoria` avaliam `is_superuser` primeiro (semântica do Django). O `dashboard_auditoria` (que é **por empresa**) agora redireciona o superuser sem tenant para o `super_admin`, em vez de um 403 opaco. 2 testes de regressão.
- **Gargalo 3 — base de embeddings suja e testes não herméticos**: os testes de RAG escrevem no Postgres de **dev** (que não é rollback pelo test DB) e deixavam linhas de tenants que já não existem — foi o que poluiu `test_camadas` na rodada 1 (69 linhas órfãs). Criado `manage.py rag_limpar_orfaos` (`--dry-run` obrigatório para inspeção) e a fixture **`pgvector_isolado`, autouse em `rag/tests/`**, que apaga ao fim de cada teste apenas o que ele criou. Verificado: base foi de 69 → 0 e continua em 0 depois de rodar os testes de RAG. Bug próprio do comando (`values_list` devolvendo UUID, tratado como objeto) corrigido.
- **Novos testes**: `rag/tests/test_higiene_embeddings.py` — 5 funções (comando recusa sem pgvector, dry-run não apaga e a execução remove órfão, fixture é autouse, `pytest.ini` tem `--timeout=300`, contrato de isolamento por tenant).
- **Docs**: `docs/standards/cicd.md` ganhou o gate de timeout, a seção "Rodar a suíte em máquina pequena (8 GB)" (receita 1 arquivo/processo) e a nota sobre a base de embeddings; `AGENTS.md` ganhou o comando `rag_limpar_orfaos --dry-run`.
- **Gates**: `ruff check .` limpo · `ruff format --check` (496 arquivos) limpo · `git diff --check` limpo · `uv lock --check` OK · `docker compose config` OK · ratchet em **657** (baseline 658, rebaixado: a rodada reduziu a dívida em vez de mascará-la).

## 12. Critério final de pronto

A feature será considerada pronta para operação somente quando:

- todos os itens P0 estiverem `APROVADOS`;
- os itens P1 estiverem `APROVADOS` ou explicitamente aceitos como dívida;
- o fluxo E2E de agente passar;
- o isolamento de matriz/filial tiver testes negativos;
- o build de produção for reproduzível;
- backup, restore, rollback e operação estiverem documentados;
- não houver claim de conformidade sem evidência técnica;
- o responsável final aprovar a liberação.
